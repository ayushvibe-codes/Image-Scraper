"""In-memory per-user state, preferences, history, favorites, and search sessions."""
from __future__ import annotations

import secrets
import time
from dataclasses import dataclass, field
from typing import Any

from bot.settings import BotSettings

REGION_PRESETS = [
    ("US", "en"),
    ("IN", "en"),
    ("GB", "en"),
    ("DE", "de"),
    ("FR", "fr"),
    ("JP", "ja"),
    ("BR", "pt"),
    ("ES", "es"),
]



@dataclass
class SearchSession:
    session_id: str
    user_id: int
    kind: str  # "search" | "related"
    query: str
    page: int
    images: list[dict[str, Any]]
    filters: dict[str, Any] = field(default_factory=dict)
    has_next_page: bool = False
    total_results: int | None = None
    ref_image: dict[str, Any] | None = None
    created_at: float = field(default_factory=time.time)


@dataclass
class ReverseSession:
    token: str
    user_id: int
    image_input: str  # URL or data URI
    results: dict[str, dict[str, Any]] = field(default_factory=dict)
    created_at: float = field(default_factory=time.time)


class UserStore:
    """Thread-safe asyncio-friendly store for bot user preferences and sessions."""

    def __init__(self, settings: BotSettings) -> None:
        self.settings = settings
        self._filters: dict[int, dict[str, Any]] = {}
        self._prefs: dict[int, dict[str, Any]] = {}
        self._history: dict[int, list[str]] = {}
        self._favorites: dict[int, list[dict[str, Any]]] = {}
        self._sessions: dict[str, SearchSession] = {}
        self._reverse_sessions: dict[str, ReverseSession] = {}
        self._suggestions: dict[str, tuple[float, list[str]]] = {}
        self._last_request: dict[int, float] = {}
        self.total_searches = 0
        self.total_lens = 0

    def _prune(self) -> None:
        now = time.time()
        ttl = self.settings.session_ttl_seconds
        for sid in [k for k, v in self._sessions.items() if now - v.created_at > ttl]:
            self._sessions.pop(sid, None)
        for tid in [k for k, v in self._reverse_sessions.items() if now - v.created_at > ttl]:
            self._reverse_sessions.pop(tid, None)
        for tid in [k for k, (ts, _) in self._suggestions.items() if now - ts > 600]:
            self._suggestions.pop(tid, None)

    # ---- rate limiting ----
    def check_rate_limit(self, user_id: int) -> float:
        """Return 0.0 if allowed, else seconds remaining to wait."""
        cooldown = self.settings.rate_limit_seconds
        if cooldown <= 0:
            return 0.0
        now = time.monotonic()
        last = self._last_request.get(user_id, 0.0)
        remaining = cooldown - (now - last)
        if remaining > 0:
            return remaining
        if len(self._last_request) > 5000:
            self._last_request.clear()
        self._last_request[user_id] = now
        return 0.0

    # ---- filters ----
    def get_filters(self, user_id: int) -> dict[str, Any]:
        flt = self._filters.get(user_id)
        if flt is None:
            prefs = self.get_prefs(user_id)
            flt = {
                "safe": self.settings.default_safe,
                "country": prefs["country"],
                "language": prefs["language"],
            }
            self._filters[user_id] = flt
        return dict(flt)

    def set_filter(self, user_id: int, key: str, value: str | None) -> dict[str, Any]:
        flt = self.get_filters(user_id)
        if value in (None, "", "any"):
            flt.pop(key, None)
        else:
            flt[key] = value
        self._filters[user_id] = flt
        return dict(flt)

    def reset_filters(self, user_id: int) -> dict[str, Any]:
        prefs = self.get_prefs(user_id)
        flt = {
            "safe": self.settings.default_safe,
            "country": prefs["country"],
            "language": prefs["language"],
        }
        self._filters[user_id] = flt
        return dict(flt)

    # ---- prefs ----
    def get_prefs(self, user_id: int) -> dict[str, Any]:
        prefs = self._prefs.get(user_id)
        if prefs is None:
            prefs = {
                "default_mode": "card",
                "album_size": self.settings.default_album_size,
                "show_spoilers": True,
                "country": self.settings.default_country,
                "language": self.settings.default_language,
            }
            self._prefs[user_id] = prefs
        return prefs

    def toggle_pref(self, user_id: int, key: str) -> dict[str, Any]:
        prefs = self.get_prefs(user_id)
        if key == "mode":
            prefs["default_mode"] = "album" if prefs["default_mode"] == "card" else "card"
        elif key == "album":
            order = [3, 5, 8, 10]
            cur = prefs["album_size"]
            nxt = order[(order.index(cur) + 1) % len(order)] if cur in order else 5
            prefs["album_size"] = min(nxt, self.settings.max_album_size)
        elif key == "spoilers":
            prefs["show_spoilers"] = not prefs["show_spoilers"]
        elif key == "region":
            pair = (prefs["country"], prefs["language"])
            idx = REGION_PRESETS.index(pair) + 1 if pair in REGION_PRESETS else 0
            country, lang = REGION_PRESETS[idx % len(REGION_PRESETS)]
            prefs["country"] = country
            prefs["language"] = lang
            self.set_filter(user_id, "country", country)
            self.set_filter(user_id, "language", lang)
        return dict(prefs)

    # ---- history ----
    def add_history(self, user_id: int, query: str) -> None:
        q = " ".join((query or "").split())
        if not q:
            return
        items = self._history.setdefault(user_id, [])
        items[:] = [x for x in items if x.lower() != q.lower()]
        items.insert(0, q)
        del items[self.settings.max_history_per_user :]

    def get_history(self, user_id: int) -> list[str]:
        return list(self._history.get(user_id, []))

    def clear_history(self, user_id: int) -> None:
        self._history.pop(user_id, None)

    # ---- favorites ----
    def is_favorite(self, user_id: int, image: dict[str, Any]) -> bool:
        key = image.get("id") or image.get("link")
        if not key:
            return False
        return any((f.get("id") or f.get("link")) == key for f in self._favorites.get(user_id, []))

    def toggle_favorite(self, user_id: int, image: dict[str, Any]) -> bool:
        """Toggle favorite state; returns True if now saved, False if removed."""
        key = image.get("id") or image.get("link")
        if not key:
            return False
        items = self._favorites.setdefault(user_id, [])
        for i, existing in enumerate(items):
            if (existing.get("id") or existing.get("link")) == key:
                items.pop(i)
                return False
        compact = {
            "id": image.get("id"),
            "page_id": image.get("page_id"),
            "title": image.get("title"),
            "link": image.get("link"),
            "thumbnail": image.get("thumbnail"),
            "google_link": image.get("google_link"),
            "width": image.get("width"),
            "height": image.get("height"),
            "format": image.get("format"),
            "file_size": image.get("file_size"),
            "source": image.get("source"),
            "dominant_color": image.get("dominant_color"),
            "is_licensable": image.get("is_licensable"),
        }
        items.insert(0, compact)
        del items[self.settings.max_favorites_per_user :]
        return True

    def get_favorites(self, user_id: int) -> list[dict[str, Any]]:
        return list(self._favorites.get(user_id, []))

    def remove_favorite(self, user_id: int, index: int) -> bool:
        items = self._favorites.get(user_id, [])
        if 0 <= index < len(items):
            items.pop(index)
            return True
        return False

    def clear_favorites(self, user_id: int) -> None:
        self._favorites.pop(user_id, None)

    # ---- search sessions ----
    def create_session(
        self,
        user_id: int,
        kind: str,
        query: str,
        page: int,
        images: list[dict[str, Any]],
        filters: dict[str, Any] | None = None,
        has_next_page: bool = False,
        total_results: int | None = None,
        ref_image: dict[str, Any] | None = None,
    ) -> SearchSession:
        self._prune()
        sid = secrets.token_hex(4)
        session = SearchSession(
            session_id=sid,
            user_id=user_id,
            kind=kind,
            query=query,
            page=page,
            images=images,
            filters=dict(filters or {}),
            has_next_page=has_next_page,
            total_results=total_results,
            ref_image=ref_image,
        )
        self._sessions[sid] = session
        while len(self._sessions) > 200:
            self._sessions.pop(next(iter(self._sessions)))
        return session

    def get_session(self, session_id: str) -> SearchSession | None:
        self._prune()
        return self._sessions.get(session_id)

    # ---- reverse search sessions ----
    def create_reverse_session(self, user_id: int, image_input: str, match_type: str, result: dict[str, Any]) -> ReverseSession:
        self._prune()
        token = secrets.token_hex(4)
        rev = ReverseSession(
            token=token,
            user_id=user_id,
            image_input=image_input,
            results={match_type: result},
        )
        self._reverse_sessions[token] = rev
        while len(self._reverse_sessions) > 10:  # these can hold whole photos
            self._reverse_sessions.pop(next(iter(self._reverse_sessions)))
        return rev

    def get_reverse_session(self, token: str) -> ReverseSession | None:
        self._prune()
        return self._reverse_sessions.get(token)

    # ---- suggestions tokens ----
    def save_suggestions(self, items: list[dict[str, Any]]) -> str:
        self._prune()
        token = secrets.token_hex(3)
        values = [
            it.get("value") or it.get("suggestion") or (it if isinstance(it, str) else "")
            for it in items
        ]
        self._suggestions[token] = (time.time(), [v for v in values if v])
        return token

    def get_suggestion(self, token: str, idx: int) -> str | None:
        entry = self._suggestions.get(token)
        if not entry:
            return None
        _, values = entry
        if 0 <= idx < len(values):
            return values[idx]
        return None

    def metrics(self) -> dict[str, Any]:
        self._prune()
        return {
            "active_sessions": len(self._sessions),
            "total_searches": self.total_searches,
            "total_lens": self.total_lens,
            "known_users": len(self._prefs),
        }
