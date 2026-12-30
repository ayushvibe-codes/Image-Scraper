"""Search, Album, Autocomplete, and plain-text quick search handlers."""
from __future__ import annotations

from telegram import Update
from telegram.constants import ChatAction, ParseMode
from telegram.ext import ContextTypes

from bot.handlers.common import (
    check_rate_limit,
    ensure_access,
    get_ctx,
    parse_query_and_flags,
    safe_edit_text,
    send_album_batch,
    send_result_card,
)
from bot.services.progress import render, run_with_progress
from bot.services.scraper_service import FriendlyScraperError
from bot.ui import formatting as fmt
from bot.ui import keyboards as kb


async def execute_search(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    raw_args: list[str],
    force_album: int | None = None,
) -> None:
    """Shared execution flow for /search, /album, callbacks, and plain text."""
    settings, store, scraper = get_ctx(context)
    user = update.effective_user
    chat = update.effective_chat
    if not user or not chat:
        return

    base_filters = store.get_filters(user.id)
    query, filters, page = parse_query_and_flags(raw_args, base_filters)

    if not query:
        await chat.send_message(
            fmt.friendly_error(
                "missing query",
                "Please provide a search keyword or a Google Images URL.",
                "Example: /search golden retriever size=large color=brown",
            ),
            parse_mode=ParseMode.HTML,
        )
        return

    status = await chat.send_message(
        render(query, "queued", 0),
        parse_mode=ParseMode.HTML,
    )
    try:
        await chat.send_action(ChatAction.UPLOAD_PHOTO)
    except Exception:
        pass

    try:
        result = await run_with_progress(
            status, query, lambda on_stage: scraper.search(query, filters=filters, page=page, on_stage=on_stage)
        )
    except FriendlyScraperError as err:
        await safe_edit_text(status, fmt.friendly_error(err.title, err.reason, err.tip))
        return

    images = result.get("images") or []
    if not images:
        await safe_edit_text(
            status,
            fmt.friendly_error(
                "no images found",
                f"No results matched “{fmt.truncate(query, 60)}” with your current filters.",
                "Try loosening your filters with /resetfilters or using broader keywords.",
            ),
        )
        return

    store.total_searches += 1
    store.add_history(user.id, query)

    pagination = result.get("pagination") or {}
    has_next = bool(pagination.get("has_next"))
    total_results = pagination.get("total_count")

    prefs = store.get_prefs(user.id)
    album_count = force_album
    if album_count is None and prefs.get("default_mode") == "album":
        album_count = prefs.get("album_size", settings.default_album_size)

    session = store.create_session(
        user_id=user.id,
        kind="search",
        query=query,
        page=page,
        images=images,
        filters=filters,
        has_next_page=has_next,
        total_results=total_results,
    )

    if album_count is not None:
        await safe_edit_text(
            status,
            fmt.status_progress("download", "preparing album", f"Downloading up to {album_count} images…"),
        )
        caption_title = (
            f"🗂 <b>{fmt.sc('image album')}</b>  ·  <i>{fmt.sc(f'page {page}')}</i>\n"
            f"🔎 <b>{fmt.esc(fmt.truncate(query, 60))}</b>"
        )
        sent_count = await send_album_batch(chat.id, context, images, 0, album_count, caption_title)
        if sent_count > 0:
            try:
                await status.delete()
            except Exception:
                pass
            return
        await safe_edit_text(
            status,
            fmt.friendly_error(
                "album unavailable",
                "Could not download images for the album. Showing interactive card view instead.",
            ),
        )

    await send_result_card(chat.id, context, session, 0, status_msg=status)


async def search_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await ensure_access(update, context) or not await check_rate_limit(update, context):
        return
    await execute_search(update, context, list(context.args or []))


async def album_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await ensure_access(update, context) or not await check_rate_limit(update, context):
        return
    settings, store, _ = get_ctx(context)
    args = list(context.args or [])
    count = store.get_prefs(update.effective_user.id).get("album_size", settings.default_album_size)
    if args and args[-1].isdigit():
        parsed = int(args[-1])
        if 2 <= parsed <= settings.max_album_size:
            count = parsed
            args = args[:-1]
    await execute_search(update, context, args, force_album=count)


async def suggest_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await ensure_access(update, context):
        return
    _, store, scraper = get_ctx(context)
    query = " ".join(context.args or []).strip()
    if not query:
        await update.effective_message.reply_text(
            fmt.friendly_error(
                "missing term",
                "Provide a partial phrase to get Google Images suggestions.",
                "Example: /suggest neon cyberpunk",
            ),
            parse_mode=ParseMode.HTML,
        )
        return

    prefs = store.get_prefs(update.effective_user.id)
    try:
        result = await scraper.autocomplete(
            query=query,
            country=prefs["country"],
            language=prefs["language"],
            limit=10,
        )
    except FriendlyScraperError as err:
        await update.effective_message.reply_text(
            fmt.friendly_error(err.title, err.reason, err.tip),
            parse_mode=ParseMode.HTML,
        )
        return

    suggestions = result.get("suggestions") or []
    if not suggestions:
        await update.effective_message.reply_text(
            fmt.friendly_error("no suggestions", f"Google returned no suggestions for “{fmt.truncate(query, 40)}”."),
            parse_mode=ParseMode.HTML,
        )
        return

    token = store.save_suggestions(suggestions)
    text = (
        f"💡 <b>{fmt.sc('autocomplete suggestions')}</b>\n"
        f"{fmt.DIVIDER}\n"
        f"{fmt.quote(f'Tap any suggestion below to search Google Images for <b>{fmt.esc(fmt.truncate(query, 50))}</b>:')}"
    )
    await update.effective_message.reply_text(
        text,
        parse_mode=ParseMode.HTML,
        reply_markup=kb.suggestions_keyboard(suggestions, token),
    )


async def plain_text_search(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Allow users to simply type any search phrase without a command."""
    settings, _, _ = get_ctx(context)
    if not settings.allow_plain_text_search:
        return
    msg = update.effective_message
    if not msg or not msg.text or msg.text.startswith("/"):
        return
    if not await ensure_access(update, context) or not await check_rate_limit(update, context):
        return
    await execute_search(update, context, msg.text.strip().split())
