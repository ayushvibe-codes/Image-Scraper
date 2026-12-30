"""Shared handler helpers: auth, rate limits, inline flag parsing, and safe media delivery."""
from __future__ import annotations

import asyncio
import io
import logging
import re
from typing import Any

from telegram import InputMediaPhoto, Message, Update
from telegram.constants import ParseMode
from telegram.error import BadRequest as TelegramBadRequest
from telegram.ext import ContextTypes

from bot.services.media import fetch_image_bytes
from bot.services.scraper_service import ScraperService
from bot.services.user_store import SearchSession, UserStore
from bot.settings import BotSettings
from bot.ui import formatting as fmt
from bot.ui import keyboards as kb
from bot.ui import rich

logger = logging.getLogger(__name__)

# Inline flag aliases accepted in `/search query size=large color=red ...`
_FLAG_MAP = {
    "size": "size",
    "color": "color",
    "colour": "color",
    "type": "image_type",
    "image_type": "image_type",
    "aspect": "aspect_ratio",
    "aspect_ratio": "aspect_ratio",
    "fmt": "file_type",
    "format": "file_type",
    "file_type": "file_type",
    "rights": "usage_rights",
    "license": "usage_rights",
    "usage_rights": "usage_rights",
    "time": "time_period",
    "period": "time_period",
    "time_period": "time_period",
    "safe": "safe",
    "site": "site",
    "country": "country",
    "gl": "country",
    "lang": "language",
    "hl": "language",
    "location": "location",
    "loc": "location",
    "page": "page",
}

_FLAG_RE = re.compile(r"^([a-z_]+)=([^\s]+)$", re.IGNORECASE)


def get_ctx(context: ContextTypes.DEFAULT_TYPE) -> tuple[BotSettings, UserStore, ScraperService]:
    bd = context.bot_data
    return bd["settings"], bd["store"], bd["scraper"]


async def ensure_access(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    settings, _, _ = get_ctx(context)
    user = update.effective_user
    user_id = user.id if user else None
    if settings.is_user_allowed(user_id):
        return True
    text = fmt.friendly_error(
        "access restricted",
        "This bot is configured for authorized users only.",
        "Contact the bot administrator to request access.",
    )
    if update.callback_query:
        await update.callback_query.answer("Access restricted.", show_alert=True)
    elif update.effective_message:
        await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML)
    return False


async def check_rate_limit(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    _, store, _ = get_ctx(context)
    user = update.effective_user
    if not user:
        return True
    wait = store.check_rate_limit(user.id)
    if wait <= 0:
        return True
    msg = f"⏳ Please wait <b>{wait:.1f}s</b> before sending another request."
    if update.callback_query:
        await update.callback_query.answer(f"Please wait {wait:.1f}s…", show_alert=False)
    elif update.effective_message:
        await update.effective_message.reply_text(msg, parse_mode=ParseMode.HTML)
    return False


def parse_query_and_flags(raw_args: list[str], base_filters: dict[str, Any]) -> tuple[str, dict[str, Any], int]:
    """Split ``/search`` tokens into (clean_query, merged_filters, page)."""
    query_parts: list[str] = []
    filters = dict(base_filters)
    page = 1
    for token in raw_args:
        match = _FLAG_RE.match(token)
        if match:
            key = _FLAG_MAP.get(match.group(1).lower())
            if key:
                val = match.group(2).strip()
                if key == "page":
                    try:
                        page = max(1, min(3, int(val)))
                    except ValueError:
                        pass
                elif val.lower() == "any":
                    filters.pop(key, None)
                else:
                    filters[key] = val.lower() if key not in ("country", "site", "location") else val
                continue
        query_parts.append(token)
    return " ".join(query_parts).strip(), filters, page


def thumb_url(image: dict[str, Any]) -> str:
    """Scraper thumbnails are ``{"link": ...}`` dicts."""
    thumb = image.get("thumbnail")
    url = thumb.get("link") if isinstance(thumb, dict) else thumb
    return url if isinstance(url, str) and url.startswith("https://") else ""


def is_card(message) -> bool:
    """An image result card (classic photo or rich photo block)."""
    if not message:
        return False
    rich_message = message.api_kwargs.get("rich_message") or {}
    return bool(message.photo) or any(b.get("type") == "photo" for b in rich_message.get("blocks", []))


def is_rich(message) -> bool:
    return bool(message and message.api_kwargs.get("rich_message"))


async def safe_edit_text(message: Message, text: str, reply_markup=None, disable_preview: bool = True) -> None:
    try:
        await message.edit_text(
            text,
            parse_mode=ParseMode.HTML,
            reply_markup=reply_markup,
            disable_web_page_preview=disable_preview,
        )
    except TelegramBadRequest as exc:
        if "not modified" not in str(exc).lower():
            logger.debug("edit_text failed: %s", exc)


async def send_result_card(
    chat_id: int,
    context: ContextTypes.DEFAULT_TYPE,
    session: SearchSession,
    index: int,
    status_msg: Message | None = None,
    edit_msg: Message | None = None,
) -> Message | None:
    """Send or update a single image result card with smart download fallback."""
    settings, store, _ = get_ctx(context)
    images = session.images
    if not images:
        return None
    index = max(0, min(len(images) - 1, index))
    image = images[index]
    prefs = store.get_prefs(session.user_id)
    is_fav = store.is_favorite(session.user_id, image)

    caption = fmt.format_image_caption(
        image=image,
        index=index,
        total_on_page=len(images),
        query=session.query,
        page=session.page,
        has_next_page=session.has_next_page,
        show_spoilers=prefs.get("show_spoilers", True),
        mode_label="related" if session.kind == "related" else "search",
    )
    markup = kb.result_keyboard(
        session_id=session.session_id,
        index=index,
        total_on_page=len(images),
        page=session.page,
        has_next_page=session.has_next_page,
        image=image,
        is_fav=is_fav,
        can_related=bool(image.get("id") and image.get("page_id")),
    )

    candidate_urls = [u for u in (image.get("link"), thumb_url(image)) if u]

    # Rich card: photo, details and buttons in one message, edited in place
    target = edit_msg or status_msg
    if rich.ENABLED and isinstance(context.bot, rich.RichBot):
        for url in candidate_urls:
            payload = rich.rich_payload(caption, markup, url)
            try:
                if target is not None and not target.photo:
                    return await context.bot.edit_rich(chat_id, target.message_id, payload)
                if edit_msg is None:
                    return await context.bot.send_rich(chat_id, payload)
                break  # an older photo card: keep editing its media
            except TelegramBadRequest as exc:
                if "not modified" in str(exc).lower():
                    return target
                logger.debug("rich card refused: %s", exc)
        if edit_msg is not None and not edit_msg.photo:
            try:
                await edit_msg.delete()
            except Exception:
                pass
            edit_msg = None

    # Try fast URL send first when sending a fresh message
    if edit_msg is not None:
        for url in candidate_urls:
            try:
                await edit_msg.edit_media(
                    media=InputMediaPhoto(media=url, caption=caption, parse_mode=ParseMode.HTML),
                    reply_markup=markup,
                )
                return edit_msg
            except TelegramBadRequest as exc:
                if "not modified" in str(exc).lower():
                    return edit_msg
                continue

        # Fallback: download bytes & re-upload
        for url in candidate_urls:
            fetched = await fetch_image_bytes(url, timeout=settings.image_download_timeout)
            if fetched:
                data, filename = fetched
                try:
                    await edit_msg.edit_media(
                        media=InputMediaPhoto(media=io.BytesIO(data), filename=filename, caption=caption, parse_mode=ParseMode.HTML),
                        reply_markup=markup,
                    )
                    return edit_msg
                except TelegramBadRequest:
                    continue

        # Last resort: update caption or replace message
        try:
            await edit_msg.edit_caption(caption=caption, parse_mode=ParseMode.HTML, reply_markup=markup)
        except Exception:
            pass
        return edit_msg

    # Sending a brand-new card message
    for url in candidate_urls:
        try:
            sent = await context.bot.send_photo(
                chat_id=chat_id,
                photo=url,
                caption=caption,
                parse_mode=ParseMode.HTML,
                reply_markup=markup,
            )
            if status_msg:
                try:
                    await status_msg.delete()
                except Exception:
                    pass
            return sent
        except TelegramBadRequest:
            continue

    for url in candidate_urls:
        fetched = await fetch_image_bytes(url, timeout=settings.image_download_timeout)
        if fetched:
            data, filename = fetched
            try:
                sent = await context.bot.send_photo(
                    chat_id=chat_id,
                    photo=io.BytesIO(data),
                    filename=filename,
                    caption=caption,
                    parse_mode=ParseMode.HTML,
                    reply_markup=markup,
                )
                if status_msg:
                    try:
                        await status_msg.delete()
                    except Exception:
                        pass
                return sent
            except TelegramBadRequest:
                continue

    # Absolute fallback if the image host refuses every fetch
    text_fallback = caption + f"\n\n⚠️ {fmt.italic('Preview unavailable — use the Original link button below.')}"
    if status_msg:
        await safe_edit_text(status_msg, text_fallback, reply_markup=markup)
        return status_msg
    return await context.bot.send_message(
        chat_id=chat_id,
        text=text_fallback,
        parse_mode=ParseMode.HTML,
        reply_markup=markup,
        disable_web_page_preview=False,
    )


async def send_album_batch(
    chat_id: int,
    context: ContextTypes.DEFAULT_TYPE,
    images: list[dict[str, Any]],
    start_idx: int = 0,
    count: int = 5,
    caption_title: str = "",
) -> int:
    """Download & send a Telegram media group (2–10 photos). Returns count sent."""
    settings, _, _ = get_ctx(context)
    count = max(2, min(settings.max_album_size, count))
    candidates = images[start_idx : start_idx + min(count * 2, 16)]

    # Download concurrently with bounded parallelism for speed & low RAM
    sem = asyncio.Semaphore(4)

    async def _grab(img: dict[str, Any]) -> tuple[bytes, str] | None:
        async with sem:
            for url in (img.get("link"), thumb_url(img)):
                if not url:
                    continue
                got = await fetch_image_bytes(url, timeout=settings.image_download_timeout)
                if got:
                    return got
            return None

    valid: list[tuple[bytes, str]] = []
    pos = 0
    while pos < len(candidates) and len(valid) < count:
        # fetch only as many as are still needed
        batch = candidates[pos : pos + count - len(valid)]
        pos += len(batch)
        valid += [x for x in await asyncio.gather(*map(_grab, batch)) if x]

    if not valid:
        return 0

    if len(valid) == 1:  # media groups need at least two items
        data, filename = valid[0]
        await context.bot.send_photo(
            chat_id, io.BytesIO(data), filename=filename, caption=caption_title[:1000], parse_mode=ParseMode.HTML
        )
        return 1

    media: list[InputMediaPhoto] = []
    for idx, (data, filename) in enumerate(valid):
        if idx == 0 and caption_title:
            media.append(
                InputMediaPhoto(
                    media=io.BytesIO(data),
                    filename=filename,
                    caption=caption_title[:1000],
                    parse_mode=ParseMode.HTML,
                )
            )
        else:
            media.append(InputMediaPhoto(media=io.BytesIO(data), filename=filename))

    await context.bot.send_media_group(chat_id=chat_id, media=media)
    return len(valid)
