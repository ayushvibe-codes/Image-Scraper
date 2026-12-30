"""Async service bridge over the refactored google_images & google_lens scraper."""
from __future__ import annotations

import asyncio
import contextvars
import json
import logging
import sys
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from bot.settings import BotSettings, SCRAPER_DIR

# Expose the refactored scraper package root on sys.path so its internal
# module imports (google_images, google_lens, google_search, cache, config) work unchanged.
_scraper_path = str(SCRAPER_DIR)
if _scraper_path not in sys.path:
    sys.path.insert(0, _scraper_path)

import cache as scraper_cache  # noqa: E402
import config as scraper_config  # noqa: E402
import progress as scraper_progress  # noqa: E402
from google_images import api as images_api  # noqa: E402
from google_images import schemas as images_schemas  # noqa: E402
from google_lens import text as lens_text  # noqa: E402
from google_search import identity as search_identity  # noqa: E402
from schema_fields import load_query  # noqa: E402
from scraper_errors import BadRequest, Blocked, NotFound, UpstreamError  # noqa: E402

logger = logging.getLogger(__name__)


class FriendlyScraperError(Exception):
    """User-safe error carrying a concise title, reason, and helpful tip."""

    def __init__(self, title: str, reason: str, tip: str = "") -> None:
        super().__init__(reason)
        self.title = title
        self.reason = reason
        self.tip = tip


class ScraperService:
    """Async concurrency-guarded wrapper around the scraper engine."""

    def __init__(self, settings: BotSettings) -> None:
        self.settings = settings
        self._semaphore = asyncio.Semaphore(settings.max_concurrent_scrapes)
        self._executor = ThreadPoolExecutor(
            max_workers=max(2, settings.max_concurrent_scrapes),
            thread_name_prefix="scraper",
        )
        self._inflight: dict[str, tuple[asyncio.Task, list, list]] = {}

    def shutdown(self) -> None:
        try:
            search_identity.shutdown()
        except Exception as exc:
            logger.debug("Identity pool shutdown warning: %s", exc)
        self._executor.shutdown(wait=False, cancel_futures=True)

    def _map_error(self, exc: Exception) -> FriendlyScraperError:
        if isinstance(exc, FriendlyScraperError):
            return exc
        if isinstance(exc, Blocked):
            return FriendlyScraperError(
                "temporarily blocked",
                "Google paused requests or showed a verification check.",
                "Try again in a moment. Adding a sticky proxy or CAPSOLVER_API_KEY prevents this.",
            )
        if isinstance(exc, NotFound):
            return FriendlyScraperError(
                "not found",
                "That image could not be found. It may have expired or needs its full Google link.",
                "Run /search first or pass the image's full google_link.",
            )
        if isinstance(exc, BadRequest) or isinstance(exc, ValueError):
            msg = str(exc).strip()
            if len(msg) > 160:
                msg = msg[:157] + "…"
            return FriendlyScraperError(
                "invalid request",
                msg or "Please check your query or filter values and try again.",
                "Use /help for supported commands and filter options.",
            )
        if isinstance(exc, UpstreamError):
            return FriendlyScraperError(
                "connection issue",
                "Google did not respond cleanly right now. Please retry shortly.",
            )
        if isinstance(exc, asyncio.TimeoutError):
            return FriendlyScraperError(
                "request timed out",
                "The search took too long (fresh browser sessions can take up to a minute on the first run).",
                "Retry your query — once warmed up, subsequent searches are much faster.",
            )
        logger.exception("Unexpected scraper error: %s", exc)
        return FriendlyScraperError(
            "something went wrong",
            "Unable to complete your request right now. Please try again in a moment.",
        )

    async def _run(self, fn, *args, timeout: float | None = None, on_stage=None, **kwargs) -> Any:
        """Run a blocking scraper call. Identical concurrent calls share one run."""
        key = json.dumps([fn.__name__, args, kwargs], sort_keys=True, default=str) if not args else None
        entry = self._inflight.get(key) if key else None
        if entry is None:
            listeners: list = []
            last = ["queued"]
            task = asyncio.create_task(self._execute(fn, args, kwargs, listeners, last))
            entry = (task, listeners, last)
            if key:
                self._inflight[key] = entry
                task.add_done_callback(lambda _: self._inflight.pop(key, None))
            task.add_done_callback(lambda t: t.cancelled() or t.exception())
        task, listeners, last = entry
        if on_stage:
            listeners.append(on_stage)
            on_stage(last[0])
        try:
            return await asyncio.wait_for(asyncio.shield(task), timeout or self.settings.search_timeout_seconds)
        except Exception as exc:
            raise self._map_error(exc) from exc
        finally:
            if on_stage:
                listeners.remove(on_stage)

    async def _execute(self, fn, args, kwargs, listeners: list, last: list) -> Any:
        loop = asyncio.get_running_loop()

        def emit(stage: str) -> None:
            def deliver() -> None:
                last[0] = stage
                for listener in listeners:
                    listener(stage)

            loop.call_soon_threadsafe(deliver)

        def call() -> Any:
            scraper_progress.reporter.set(emit)
            return fn(*args, **kwargs)

        # The slot is held until the thread really ends, even if a waiter timed out.
        async with self._semaphore:
            return await loop.run_in_executor(self._executor, contextvars.copy_context().run, call)

    def _validate(self, schema_cls, raw: dict[str, Any]) -> dict[str, Any]:
        clean = {k: str(v) for k, v in raw.items() if v not in (None, "")}
        data, error = load_query(schema_cls, clean)
        if error:
            details = error.get("error") if isinstance(error, dict) else error
            if isinstance(details, dict):
                first_field, first_msgs = next(iter(details.items()))
                msg = first_msgs[0] if isinstance(first_msgs, list) else str(first_msgs)
                raise FriendlyScraperError("invalid filter", f"{first_field}: {msg}")
            raise FriendlyScraperError("invalid filter", "One or more parameters are invalid.")
        return data

    async def search(self, query: str, filters: dict[str, Any] | None = None, page: int = 1, on_stage=None) -> dict[str, Any]:
        raw: dict[str, Any] = {"query": query, "page": page}
        for k, v in (filters or {}).items():
            if v in (None, "", "any"):
                continue
            if k == "image_type":
                raw["type"] = v
            else:
                raw[k] = v
        data = self._validate(images_schemas.ImagesSearchSchema, raw)
        return await self._run(images_api.images_search, on_stage=on_stage, **data)

    async def autocomplete(self, query: str, country: str = "US", language: str = "en", limit: int = 10) -> dict[str, Any]:
        data = self._validate(
            images_schemas.AutocompleteSchema,
            {"query": query, "country": country, "language": language, "limit": limit},
        )
        return await self._run(images_api.autocomplete, timeout=25, **data)

    async def details(self, image_ref: str, country: str = "US", language: str = "en") -> dict[str, Any]:
        data = self._validate(
            images_schemas.ImageSchema,
            {"image": image_ref, "country": country, "language": language},
        )
        return await self._run(images_api.image_details, **data)

    async def related(
        self,
        image_ref: str,
        page: int = 1,
        query: str | None = None,
        country: str = "US",
        language: str = "en",
        safe: str | None = None,
    ) -> dict[str, Any]:
        raw: dict[str, Any] = {"image": image_ref, "page": page, "country": country, "language": language}
        if query:
            raw["query"] = query
        if safe:
            raw["safe"] = safe
        data = self._validate(images_schemas.RelatedImagesSchema, raw)
        return await self._run(images_api.related_images, **data)

    async def reverse_search(
        self,
        image_input: str,
        match: str = "exact",
        country: str = "US",
        language: str = "en",
    ) -> dict[str, Any]:
        data = self._validate(
            images_schemas.ReverseSearchSchema,
            {"image": image_input, "match": match, "country": country, "language": language},
        )
        return await self._run(images_api.reverse_search, **data)

    async def extract_text(self, image_input: str, language: str | None = None) -> dict[str, Any]:
        return await self._run(lens_text.text, image_input, language=language, timeout=60)

    def clear_cache(self) -> int:
        return scraper_cache.clear_cache()

    def get_status(self) -> dict[str, Any]:
        pool = {}
        try:
            pool = search_identity.pool_status()
        except Exception:
            pass
        return {
            "cache": scraper_cache.cache_stats(),
            "pool": {
                "active_identities": len(pool.get("identities") or []),
                "minting": pool.get("minting", 0),
                "waiting": pool.get("waiting", 0),
            },
            "proxy_configured": bool(scraper_config.GOOGLE_IMAGES_PROXY),
            "capsolver_configured": bool(scraper_config.CAPSOLVER_API_KEY),
        }
