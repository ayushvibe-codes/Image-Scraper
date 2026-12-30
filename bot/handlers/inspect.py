"""Inspect & Google Lens handlers: /details, /related, /reverse, /ocr, and photo upload."""
from __future__ import annotations

import base64

from telegram import Message, Update
from telegram.constants import ChatAction, ParseMode
from telegram.ext import ContextTypes

from bot.handlers.common import check_rate_limit, ensure_access, get_ctx, safe_edit_text, send_result_card
from bot.services.scraper_service import FriendlyScraperError
from bot.ui import formatting as fmt
from bot.ui import keyboards as kb


async def _extract_photo_data_uri(msg: Message) -> str | None:
    """Download a Telegram photo/image document and return a data:image/... URI."""
    target_file = None
    mime = "image/jpeg"
    if msg.photo:
        target_file = await msg.photo[-1].get_file()
    elif msg.document and (msg.document.mime_type or "").startswith("image/"):
        target_file = await msg.document.get_file()
        mime = msg.document.mime_type or "image/jpeg"
    if not target_file:
        return None
    raw = await target_file.download_as_bytearray()
    encoded = base64.b64encode(bytes(raw)).decode("ascii")
    return f"data:{mime};base64,{encoded}"


async def _resolve_image_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> str | None:
    if context.args:
        return context.args[0].strip()
    msg = update.effective_message
    if not msg:
        return None
    if msg.photo or (msg.document and (msg.document.mime_type or "").startswith("image/")):
        return await _extract_photo_data_uri(msg)
    if msg.reply_to_message:
        return await _extract_photo_data_uri(msg.reply_to_message)
    return None


async def details_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await ensure_access(update, context) or not await check_rate_limit(update, context):
        return
    _, store, scraper = get_ctx(context)
    msg = update.effective_message
    if not context.args:
        await msg.reply_text(
            fmt.friendly_error(
                "missing image reference",
                "Pass an image ID or its full Google Images permalink.",
                "Example: /details jUS0xT_ulT-SUM",
            ),
            parse_mode=ParseMode.HTML,
        )
        return

    ref = context.args[0].strip()
    prefs = store.get_prefs(update.effective_user.id)
    status = await msg.reply_text(
        fmt.status_progress("scrape", "fetching image details", "Reading source metadata & license info…"),
        parse_mode=ParseMode.HTML,
    )
    try:
        details = await scraper.details(ref, country=prefs["country"], language=prefs["language"])
    except FriendlyScraperError as err:
        await safe_edit_text(status, fmt.friendly_error(err.title, err.reason, err.tip))
        return

    await safe_edit_text(
        status,
        fmt.format_details_card(details),
        reply_markup=kb.details_keyboard(None, None, details),
    )


async def related_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await ensure_access(update, context) or not await check_rate_limit(update, context):
        return
    _, store, scraper = get_ctx(context)
    msg = update.effective_message
    if not context.args:
        await msg.reply_text(
            fmt.friendly_error(
                "missing image reference",
                "Pass an image ID or its full Google Images permalink.",
                "Example: /related jUS0xT_ulT-SUM",
            ),
            parse_mode=ParseMode.HTML,
        )
        return

    ref = context.args[0].strip()
    page = 1
    if len(context.args) > 1 and context.args[1].isdigit():
        page = max(1, min(3, int(context.args[1])))

    prefs = store.get_prefs(update.effective_user.id)
    flt = store.get_filters(update.effective_user.id)
    status = await msg.reply_text(
        fmt.status_progress("scrape", "finding similar images", "Querying Google Images visual cluster…"),
        parse_mode=ParseMode.HTML,
    )
    try:
        result = await scraper.related(
            image_ref=ref,
            page=page,
            country=prefs["country"],
            language=prefs["language"],
            safe=flt.get("safe"),
        )
    except FriendlyScraperError as err:
        await safe_edit_text(status, fmt.friendly_error(err.title, err.reason, err.tip))
        return

    images = result.get("images") or []
    if not images:
        await safe_edit_text(
            status,
            fmt.friendly_error("no similar images", "Google returned no related images for that reference."),
        )
        return

    store.total_searches += 1
    pagination = result.get("pagination") or {}
    session = store.create_session(
        user_id=update.effective_user.id,
        kind="related",
        query=f"Similar to {ref[:20]}",
        page=page,
        images=images,
        filters=flt,
        has_next_page=bool(pagination.get("has_next")),
        ref_image={"id": ref},
    )
    await send_result_card(msg.chat_id, context, session, 0, status_msg=status)


async def reverse_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await ensure_access(update, context) or not await check_rate_limit(update, context):
        return
    _, store, scraper = get_ctx(context)
    msg = update.effective_message
    match_type = "exact"
    args = list(context.args or [])
    if args and args[-1].lower() in ("exact", "visual"):
        match_type = args[-1].lower()
        context.args = args[:-1]

    image_input = await _resolve_image_input(update, context)
    if not image_input:
        await msg.reply_text(
            fmt.friendly_error(
                "missing image",
                "Send a photo, reply to an image with /reverse, or pass a direct image URL.",
                "Example: /reverse https://example.com/photo.jpg visual",
            ),
            parse_mode=ParseMode.HTML,
        )
        return

    prefs = store.get_prefs(update.effective_user.id)
    status = await msg.reply_text(
        fmt.status_progress("scrape", "running google lens", f"Searching {match_type} matches…"),
        parse_mode=ParseMode.HTML,
    )
    try:
        await msg.chat.send_action(ChatAction.TYPING)
    except Exception:
        pass

    try:
        result = await scraper.reverse_search(
            image_input=image_input,
            match=match_type,
            country=prefs["country"],
            language=prefs["language"],
        )
    except FriendlyScraperError as err:
        await safe_edit_text(status, fmt.friendly_error(err.title, err.reason, err.tip))
        return

    store.total_lens += 1
    rev = store.create_reverse_session(update.effective_user.id, image_input, match_type, result)
    await safe_edit_text(
        status,
        fmt.format_reverse_results(result, match_type),
        reply_markup=kb.reverse_keyboard(rev.token, match_type),
    )


async def ocr_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await ensure_access(update, context) or not await check_rate_limit(update, context):
        return
    _, store, scraper = get_ctx(context)
    msg = update.effective_message
    image_input = await _resolve_image_input(update, context)
    if not image_input:
        await msg.reply_text(
            fmt.friendly_error(
                "missing image",
                "Reply /ocr to any photo or pass an image URL to extract its text.",
                "Example: /ocr https://example.com/receipt.png",
            ),
            parse_mode=ParseMode.HTML,
        )
        return

    status = await msg.reply_text(
        fmt.status_progress("scrape", "extracting text (ocr)", "Scanning image via Google Lens…"),
        parse_mode=ParseMode.HTML,
    )
    try:
        result = await scraper.extract_text(image_input)
    except FriendlyScraperError as err:
        await safe_edit_text(status, fmt.friendly_error(err.title, err.reason, err.tip))
        return

    store.total_lens += 1
    extracted = (result.get("text") or "").strip()
    lang = result.get("language") or "auto"
    if not extracted:
        await safe_edit_text(
            status,
            fmt.friendly_error("no text detected", "Google Lens did not find readable text in that image."),
        )
        return

    display = extracted if len(extracted) <= 3400 else extracted[:3397] + "…"
    card = "\n".join([
        f"📝 <b>{fmt.sc('extracted text (ocr)')}</b>  ·  <i>{fmt.esc(lang)}</i>",
        fmt.DIVIDER,
        fmt.quote(fmt.esc(display), expandable=len(display) > 500),
    ])
    await safe_edit_text(status, card)


async def photo_reverse_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Automatically run Google Lens when a user sends a photo directly."""
    msg = update.effective_message
    if not msg:
        return
    # Respect caption commands like /ocr or /reverse visual
    caption = (msg.caption or "").strip().lower()
    if caption.startswith("/ocr"):
        context.args = []
        await ocr_command(update, context)
        return
    if "visual" in caption:
        context.args = ["visual"]
    else:
        context.args = ["exact"]
    await reverse_command(update, context)
