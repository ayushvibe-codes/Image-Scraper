"""Thread-safe in-memory LRU + TTL response cache for the scraper engine.

Tracks hit/miss counts, supports manual clearing, and stores JSON snapshots
so callers mutating returned dicts never corrupt cached entries.
"""
from __future__ import annotations

import json
import threading
import time
import zlib
from collections import OrderedDict
from datetime import timedelta
from typing import Any, Callable

_store: OrderedDict[str, tuple[float, bytes]] = OrderedDict()
_lock = threading.Lock()
_hits = 0
_misses = 0
MAX_ENTRIES = 300
MAX_BYTES = 24 * 1024 * 1024  # compressed payload cap


def _make_key(namespace: str, data: dict[str, Any]) -> str:
    return f"{namespace}:{json.dumps(data, sort_keys=True, default=str)}"


def _prune_locked(now: float) -> None:
    expired = [k for k, (expires, _) in _store.items() if expires <= now]
    for k in expired:
        _store.pop(k, None)
    while len(_store) >= MAX_ENTRIES:
        _store.popitem(last=False)


def cached_call(
    namespace: str,
    data: dict[str, Any],
    fn: Callable[..., Any],
    ttl: timedelta | Callable[[dict[str, Any], Any], timedelta | None] | None,
    cache: bool = True,
    refresh: bool = False,
) -> Any:
    """Serve ``fn(**data)`` from memory for ``ttl``, else run and cache it."""
    global _hits, _misses
    if not (cache and ttl):
        return fn(**data)

    key = _make_key(namespace, data)
    now = time.time()

    if not refresh:
        with _lock:
            hit = _store.get(key)
            if hit and hit[0] > now:
                _store.move_to_end(key)
                _hits += 1
                payload = hit[1]
            else:
                if hit:
                    _store.pop(key, None)
                _misses += 1
                payload = None
        if payload is not None:
            return json.loads(zlib.decompress(payload))

    result = fn(**data)
    keep = ttl(data, result) if callable(ttl) else ttl
    if not keep:
        return result

    encoded = zlib.compress(json.dumps(result, ensure_ascii=False).encode(), 3)
    expires_at = time.time() + keep.total_seconds()
    with _lock:
        if len(_store) >= MAX_ENTRIES:
            _prune_locked(time.time())
        _store[key] = (expires_at, encoded)
        _store.move_to_end(key)
        size = sum(len(v) for _, v in _store.values())
        while size > MAX_BYTES and len(_store) > 1:
            size -= len(_store.popitem(last=False)[1][1])
    return result


def clear_cache() -> int:
    """Drop all cached entries and return how many were removed."""
    with _lock:
        count = len(_store)
        _store.clear()
        return count


def cache_stats() -> dict[str, Any]:
    """Return live cache metrics (purging expired keys first)."""
    now = time.time()
    with _lock:
        expired = [k for k, (expires, _) in _store.items() if expires <= now]
        for k in expired:
            _store.pop(k, None)
        entries = len(_store)
        hits = _hits
        misses = _misses
    total = hits + misses
    hit_rate = round((hits / total) * 100, 1) if total else 0.0
    return {
        "entries": entries,
        "max_entries": MAX_ENTRIES,
        "hits": hits,
        "misses": misses,
        "hit_rate": hit_rate,
    }
