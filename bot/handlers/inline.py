"""Inline mode: ``@BotUsername query`` in any chat."""
from __future__ import annotations

import asyncio
import logging

from telegram import InlineQueryResultPhoto, InlineQueryResultsButton, Update
from telegram.error import BadRequest
from telegram.ext import ContextTypes

from bot.handlers.common import get_ctx, parse_query_and_flags, thumb_url
from bot.services.scraper_service import FriendlyScraperError
from bot.ui import formatting as fmt

logger = logging.getLogger(__name__)

PER_PAGE = 20
DEBOUNCE = 0.8      # wait for the user to stop typing
ANSWER_BUDGET = 8   # inline queries expire quickly
_latest: dict[int, str] = {}
_background: set[asyncio.Task] = set()


def build_results(images: list[dict], start: int) -> list[InlineQueryResultPhoto]:
    results = []
    for i, img in enumerate(images[start:start + PER_PAGE], start=start):
        link = img.get("link") or ""
        thumb = thumb_url(img)
        if not link.startswith("https://"):
            link = ""
        # Telegram only accepts JPEG photos here; Google thumbnails are JPEG.
        is_jpeg = link.split("?")[0].lower().endswith((".jpg", ".jpeg"))
        photo = link if is_jpeg else thumb
        if not photo:
            continue
        source = img.get("source") or {}
        title = fmt.truncate(img.get("title") or "Image", 90)
        caption = f"<b>{fmt.esc(title)}</b>"
        if source.get("page_link"):
            caption += f"\n🌐 {fmt.link(source.get('name') or 'Source', source['page_link'])}"
        results.append(InlineQueryResultPhoto(
            id=str(i),
            photo_url=photo,
            thumbnail_url=thumb or photo,
            photo_width=img.get("width") if is_jpeg else None,
            photo_height=img.get("height") if is_jpeg else None,
            title=title,
            caption=caption[:1024],
            parse_mode="HTML",
        ))
    return results


async def _answer(query, results, *, note: str = "", next_offset: str = "", cache_time: int = 0) -> None:
    button = InlineQueryResultsButton(text=note, start_parameter="inline") if note else None
    try:
        await query.answer(results, next_offset=next_offset, cache_time=cache_time, is_personal=True, button=button)
    except BadRequest as exc:  # expired query, or one bad URL
        logger.debug("inline answer failed: %s", exc)


async def inline_query_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.inline_query
    settings, store, scraper = get_ctx(context)
    user_id = query.from_user.id
    if not settings.is_user_allowed(user_id):
        await _answer(query, [], note="Access restricted")
        return

    text, filters, _ = parse_query_and_flags(query.query.split(), store.get_filters(user_id))
    if len(text) < 2:
        await _answer(query, [], note="Type something to search images")
        return

    if not query.offset:
        _latest[user_id] = query.id
        await asyncio.sleep(DEBOUNCE)
        if _latest.get(user_id) != query.id:
            return
        _latest.pop(user_id, None)

    try:
        page, start = (int(x) for x in query.offset.split(":")) if query.offset else (1, 0)
    except ValueError:
        page, start = 1, 0

    task = asyncio.create_task(scraper.search(text, filters=filters, page=page))
    _background.add(task)
    task.add_done_callback(_background.discard)
    task.add_done_callback(lambda t: t.cancelled() or t.exception())
    done, _ = await asyncio.wait({task}, timeout=ANSWER_BUDGET)
    if not done:  # the search keeps running and fills the cache
        await _answer(query, [], note="⏳ Still searching: retype in a moment", next_offset="")
        return
    try:
        data = task.result()
    except FriendlyScraperError as err:
        await _answer(query, [], note=f"⚠️ {err.title}: try again"[:60])
        return

    images = data.get("images") or []
    results = build_results(images, start)
    end = start + PER_PAGE
    if end < len(images):
        next_offset = f"{page}:{end}"
    elif (data.get("pagination") or {}).get("has_next"):
        next_offset = f"{page + 1}:0"
    else:
        next_offset = ""
    note = "" if results or start else "No images found"
    await _answer(query, results, note=note, next_offset=next_offset, cache_time=300 if results else 0)
