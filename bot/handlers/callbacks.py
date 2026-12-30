"""Inline keyboard callback router."""
from __future__ import annotations

import io
import logging

from telegram import Update
from telegram.constants import ParseMode
from telegram.error import BadRequest as TelegramBadRequest
from telegram.ext import ContextTypes

from bot.handlers.common import (
    ensure_access,
    get_ctx,
    is_card,
    is_rich,
    safe_edit_text,
    send_album_batch,
    send_result_card,
)
from bot.handlers.filters import render_filters_panel, render_settings_panel
from bot.handlers.search import execute_search
from bot.services.media import fetch_image_bytes
from bot.services.progress import run_with_progress
from bot.services.scraper_service import FriendlyScraperError
from bot.ui import formatting as fmt
from bot.ui import keyboards as kb

logger = logging.getLogger(__name__)


async def callback_router(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not query or not query.data:
        return
    if not await ensure_access(update, context):
        return

    data = query.data
    user = update.effective_user
    chat = update.effective_chat
    msg = query.message
    settings, store, scraper = get_ctx(context)

    if data == "noop":
        await query.answer()
        return

    # ---- Help tabs ----
    if data.startswith("help:"):
        cat = data.split(":", 1)[1]
        await query.answer()
        await safe_edit_text(msg, fmt.help_message(cat), reply_markup=kb.help_keyboard(cat))
        return

    # ---- Filters studio ----
    if data == "flt:menu":
        await query.answer()
        text, markup = render_filters_panel(user.id, store.get_filters(user.id))
        if is_card(msg):
            await chat.send_message(text, parse_mode=ParseMode.HTML, reply_markup=markup)
        else:
            await safe_edit_text(msg, text, reply_markup=markup)
        return

    if data == "flt:reset":
        flt = store.reset_filters(user.id)
        await query.answer("Filters reset!", show_alert=False)
        text, markup = render_filters_panel(user.id, flt)
        await safe_edit_text(msg, text, reply_markup=markup)
        return

    if data.startswith("flt:cat:"):
        cat = data.split(":", 2)[2]
        await query.answer()
        cur = store.get_filters(user.id).get(cat)
        label = kb.FILTER_LABELS.get(cat, cat)
        cur_val = fmt.esc(cur or "any")
        text = (
            f"🎛 <b>{fmt.sc('choose filter')}</b> · <b>{fmt.esc(label)}</b>\n"
            f"{fmt.DIVIDER}\n"
            f"{fmt.quote(f'Current value: <b>{cur_val}</b>')}"
        )
        await safe_edit_text(msg, text, reply_markup=kb.filter_options_keyboard(cat, cur))
        return

    if data.startswith("flt:set:"):
        _, _, cat, val = data.split(":", 3)
        flt = store.set_filter(user.id, cat, val)
        await query.answer(f"{cat} → {val}", show_alert=False)
        text, markup = render_filters_panel(user.id, flt)
        await safe_edit_text(msg, text, reply_markup=markup)
        return

    # ---- Settings ----
    if data == "set:menu":
        await query.answer()
        text, markup = render_settings_panel(store.get_prefs(user.id))
        if is_card(msg):
            await chat.send_message(text, parse_mode=ParseMode.HTML, reply_markup=markup)
        else:
            await safe_edit_text(msg, text, reply_markup=markup)
        return

    if data.startswith("set:tog:"):
        key = data.split(":", 2)[2]
        prefs = store.toggle_pref(user.id, key)
        await query.answer("Updated!", show_alert=False)
        text, markup = render_settings_panel(prefs)
        await safe_edit_text(msg, text, reply_markup=markup)
        return

    # ---- History ----
    if data == "hist:list":
        await query.answer()
        items = store.get_history(user.id)
        if not items:
            await chat.send_message(
                f"🕘 <b>{fmt.sc('search history')}</b>\n{fmt.DIVIDER}\n{fmt.quote('No searches yet.')}",
                parse_mode=ParseMode.HTML,
            )
            return
        text = f"🕘 <b>{fmt.sc('recent searches')}</b>  <code>{len(items)}</code>\n{fmt.DIVIDER}"
        await chat.send_message(text, parse_mode=ParseMode.HTML, reply_markup=kb.history_keyboard(items))
        return

    if data == "hist:clear":
        store.clear_history(user.id)
        await query.answer("History cleared.", show_alert=False)
        await safe_edit_text(
            msg,
            f"🕘 <b>{fmt.sc('search history')}</b>\n{fmt.DIVIDER}\n{fmt.quote('History cleared.')}",
        )
        return

    if data.startswith("hist:run:"):
        idx = int(data.split(":", 2)[2])
        items = store.get_history(user.id)
        if 0 <= idx < len(items):
            await query.answer(f"Searching: {items[idx][:25]}")
            await execute_search(update, context, items[idx].split())
        else:
            await query.answer("Entry expired.", show_alert=True)
        return

    # ---- Suggestions ----
    if data.startswith("sug:"):
        _, token, idx_s = data.split(":", 2)
        term = store.get_suggestion(token, int(idx_s))
        if not term:
            await query.answer("Suggestions expired. Run /suggest again.", show_alert=True)
            return
        await query.answer(f"Searching: {term[:25]}")
        await execute_search(update, context, term.split())
        return

    # ---- Favorites ----
    if data.startswith("fav:list:"):
        page = int(data.split(":", 2)[2])
        await query.answer()
        items = store.get_favorites(user.id)
        if not items:
            text = f"⭐ <b>{fmt.sc('saved favorites')}</b>\n{fmt.DIVIDER}\n{fmt.quote('No saved images yet.')}"
            if is_card(msg):
                await chat.send_message(text, parse_mode=ParseMode.HTML)
            else:
                await safe_edit_text(msg, text)
            return
        text = f"⭐ <b>{fmt.sc('saved favorites')}</b>  <code>{len(items)}</code>\n{fmt.DIVIDER}"
        if is_card(msg):
            await chat.send_message(text, parse_mode=ParseMode.HTML, reply_markup=kb.favorites_keyboard(items, page))
        else:
            await safe_edit_text(msg, text, reply_markup=kb.favorites_keyboard(items, page))
        return

    if data == "fav:clear":
        store.clear_favorites(user.id)
        await query.answer("Favorites cleared.")
        await safe_edit_text(msg, f"⭐ <b>{fmt.sc('saved favorites')}</b>\n{fmt.DIVIDER}\n{fmt.quote('Cleared.')}")
        return

    if data.startswith("fav:del:"):
        _, _, idx_s, page_s = data.split(":", 3)
        store.remove_favorite(user.id, int(idx_s))
        await query.answer("Removed from favorites.")
        items = store.get_favorites(user.id)
        if not items:
            await safe_edit_text(msg, f"⭐ <b>{fmt.sc('saved favorites')}</b>\n{fmt.DIVIDER}\n{fmt.quote('No saved images yet.')}")
            return
        await safe_edit_text(
            msg,
            f"⭐ <b>{fmt.sc('saved favorites')}</b>  <code>{len(items)}</code>\n{fmt.DIVIDER}",
            reply_markup=kb.favorites_keyboard(items, int(page_s)),
        )
        return

    if data.startswith("fav:open:"):
        idx = int(data.split(":", 2)[2])
        items = store.get_favorites(user.id)
        if not (0 <= idx < len(items)):
            await query.answer("Favorite not found.", show_alert=True)
            return
        await query.answer()
        session = store.create_session(
            user_id=user.id,
            kind="search",
            query="Saved Favorites",
            page=1,
            images=items,
        )
        await send_result_card(chat.id, context, session, idx)
        return

    if data.startswith("fav:t:"):
        _, _, sid, idx_s = data.split(":", 3)
        session = store.get_session(sid)
        if not session:
            await query.answer("Session expired. Search again.", show_alert=True)
            return
        idx = int(idx_s)
        img = session.images[idx]
        saved = store.toggle_favorite(user.id, img)
        await query.answer("★ Saved to favorites!" if saved else "Removed from favorites.")
        if is_rich(msg):
            await send_result_card(chat.id, context, session, idx, edit_msg=msg)
            return
        markup = kb.result_keyboard(
            session_id=session.session_id,
            index=idx,
            total_on_page=len(session.images),
            page=session.page,
            has_next_page=session.has_next_page,
            image=img,
            is_fav=saved,
            can_related=bool(img.get("id") and img.get("page_id")),
        )
        try:
            await msg.edit_reply_markup(reply_markup=markup)
        except TelegramBadRequest:
            pass
        return

    # ---- Card navigation ----
    if data.startswith("nav:"):
        _, sid, idx_s = data.split(":", 2)
        session = store.get_session(sid)
        if not session:
            await query.answer("Session expired. Run a new search.", show_alert=True)
            return
        await query.answer()
        idx = int(idx_s)
        if msg.photo or is_rich(msg):
            await send_result_card(chat.id, context, session, idx, edit_msg=msg)
        else:
            try:
                await msg.delete()
            except Exception:
                pass
            await send_result_card(chat.id, context, session, idx)
        return

    # ---- List view ----
    if data.startswith("list:"):
        _, sid, start_s = data.split(":", 2)
        session = store.get_session(sid)
        if not session:
            await query.answer("Session expired. Run a new search.", show_alert=True)
            return
        await query.answer()
        start_idx = int(start_s)
        text = fmt.format_grid_list(
            session.images,
            session.query,
            session.page,
            start_idx,
            total_results=session.total_results,
        )
        markup = kb.list_keyboard(session.session_id, start_idx, len(session.images), session.page, session.has_next_page)
        if msg.photo:
            try:
                await msg.delete()
            except Exception:
                pass
            await chat.send_message(text, parse_mode=ParseMode.HTML, reply_markup=markup, disable_web_page_preview=True)
        else:
            await safe_edit_text(msg, text, reply_markup=markup)
        return

    # ---- Send album batch ----
    if data.startswith("alb:"):
        _, sid, start_s, count_s = data.split(":", 3)
        session = store.get_session(sid)
        if not session:
            await query.answer("Session expired. Run a new search.", show_alert=True)
            return
        await query.answer("Downloading album images…")
        start_idx = int(start_s)
        count = int(count_s)
        status = await chat.send_message(
            fmt.status_progress("download", "preparing album", f"Fetching up to {count} images…"),
            parse_mode=ParseMode.HTML,
        )
        title = f"🗂 <b>{fmt.sc('album')}</b> · <b>{fmt.esc(fmt.truncate(session.query, 55))}</b>"
        sent = await send_album_batch(chat.id, context, session.images, start_idx, count, title)
        if sent > 0:
            try:
                await status.delete()
            except Exception:
                pass
        else:
            await safe_edit_text(
                status,
                fmt.friendly_error("album failed", "Could not download those images directly."),
            )
        return

    # ---- Download as uncompressed file ----
    if data.startswith("doc:"):
        _, sid, idx_s = data.split(":", 2)
        session = store.get_session(sid)
        if not session:
            await query.answer("Session expired.", show_alert=True)
            return
        img = session.images[int(idx_s)]
        url = img.get("link")
        if not url:
            await query.answer("No direct file URL available.", show_alert=True)
            return
        await query.answer("Downloading full file…")
        got = await fetch_image_bytes(url, timeout=settings.image_download_timeout, as_document=True)
        if not got:
            await chat.send_message(
                fmt.friendly_error("download failed", "The source server blocked direct download.", "Use the Original button to open it in your browser."),
                parse_mode=ParseMode.HTML,
            )
            return
        raw, fname = got
        await chat.send_document(
            document=io.BytesIO(raw),
            filename=fname,
            caption=f"📎 <b>{fmt.esc(fmt.truncate(img.get('title') or 'Original image', 80))}</b>",
            parse_mode=ParseMode.HTML,
        )
        return

    # ---- Next / previous Google page ----
    if data.startswith("pg:"):
        _, sid, page_s = data.split(":", 2)
        session = store.get_session(sid)
        if not session:
            await query.answer("Session expired.", show_alert=True)
            return
        target_page = max(1, min(3, int(page_s)))
        await query.answer(f"Loading page {target_page}…")
        status = await chat.send_message(
            fmt.status_progress("scrape", f"loading page {target_page}", f"Query: {fmt.truncate(session.query, 50)}"),
            parse_mode=ParseMode.HTML,
        )
        try:
            if session.kind == "related" and session.ref_image:
                ref = session.ref_image.get("google_link") or session.ref_image.get("id")
                result = await scraper.related(
                    ref,
                    page=target_page,
                    query=session.ref_image.get("origin_query"),
                    country=session.filters.get("country", "US"),
                    language=session.filters.get("language", "en"),
                    safe=session.filters.get("safe"),
                )
            else:
                result = await run_with_progress(
                    status,
                    session.query,
                    lambda on_stage: scraper.search(
                        session.query, filters=session.filters, page=target_page, on_stage=on_stage
                    ),
                )
        except FriendlyScraperError as err:
            await safe_edit_text(status, fmt.friendly_error(err.title, err.reason, err.tip))
            return

        images = result.get("images") or []
        if not images:
            await safe_edit_text(
                status,
                fmt.friendly_error("no more images", f"Google returned no results for page {target_page}."),
            )
            return

        pg = result.get("pagination") or {}
        new_session = store.create_session(
            user_id=user.id,
            kind=session.kind,
            query=session.query,
            page=target_page,
            images=images,
            filters=session.filters,
            has_next_page=bool(pg.get("has_next")),
            total_results=pg.get("total_count"),
            ref_image=session.ref_image,
        )
        await send_result_card(chat.id, context, new_session, 0, status_msg=status)
        return

    # ---- Image details ----
    if data.startswith("det:"):
        _, sid, idx_s = data.split(":", 2)
        session = store.get_session(sid)
        if not session:
            await query.answer("Session expired.", show_alert=True)
            return
        idx = int(idx_s)
        img = session.images[idx]
        ref = img.get("google_link") or img.get("id")
        if not ref:
            await query.answer("No details link available.", show_alert=True)
            return
        await query.answer("Fetching image details…")
        status = await chat.send_message(
            fmt.status_progress("scrape", "fetching details", fmt.truncate(img.get("title") or "", 50)),
            parse_mode=ParseMode.HTML,
        )
        try:
            details = await scraper.details(
                ref,
                country=session.filters.get("country", "US"),
                language=session.filters.get("language", "en"),
            )
        except FriendlyScraperError as err:
            await safe_edit_text(status, fmt.friendly_error(err.title, err.reason, err.tip))
            return
        await safe_edit_text(
            status,
            fmt.format_details_card(details),
            reply_markup=kb.details_keyboard(sid, idx, details),
        )
        return

    # ---- Related / Similar images ----
    if data.startswith("rel:"):
        _, sid, idx_s = data.split(":", 2)
        session = store.get_session(sid)
        if not session:
            await query.answer("Session expired.", show_alert=True)
            return
        idx = int(idx_s)
        img = session.images[idx]
        ref = img.get("google_link") or img.get("id")
        if not ref:
            await query.answer("Similar search unavailable for this image.", show_alert=True)
            return
        await query.answer("Finding similar images…")
        status = await chat.send_message(
            fmt.status_progress("scrape", "finding similar images", fmt.truncate(img.get("title") or "", 50)),
            parse_mode=ParseMode.HTML,
        )
        try:
            result = await scraper.related(
                ref,
                page=1,
                query=session.query if session.kind == "search" else None,
                country=session.filters.get("country", "US"),
                language=session.filters.get("language", "en"),
                safe=session.filters.get("safe"),
            )
        except FriendlyScraperError as err:
            await safe_edit_text(status, fmt.friendly_error(err.title, err.reason, err.tip))
            return

        images = result.get("images") or []
        if not images:
            await safe_edit_text(status, fmt.friendly_error("no similar images", "No look-alike images were returned."))
            return

        pg = result.get("pagination") or {}
        rel_session = store.create_session(
            user_id=user.id,
            kind="related",
            query=f"Similar: {fmt.truncate(img.get('title') or session.query, 35)}",
            page=1,
            images=images,
            filters=session.filters,
            has_next_page=bool(pg.get("has_next")),
            ref_image={
                "id": img.get("id"),
                "google_link": img.get("google_link"),
                "origin_query": session.query if session.kind == "search" else None,
            },
        )
        await send_result_card(chat.id, context, rel_session, 0, status_msg=status)
        return

    # ---- Lens reverse search from card ----
    if data.startswith("lens:"):
        _, sid, idx_s, match_type = data.split(":", 3)
        session = store.get_session(sid)
        if not session:
            await query.answer("Session expired.", show_alert=True)
            return
        img = session.images[int(idx_s)]
        target_url = img.get("link") or img.get("thumbnail")
        if not target_url:
            await query.answer("No image URL available for Lens.", show_alert=True)
            return
        await query.answer("Running Google Lens…")
        status = await chat.send_message(
            fmt.status_progress("scrape", "google lens reverse search", f"Mode: {match_type}"),
            parse_mode=ParseMode.HTML,
        )
        try:
            result = await scraper.reverse_search(
                target_url,
                match=match_type,
                country=session.filters.get("country", "US"),
                language=session.filters.get("language", "en"),
            )
        except FriendlyScraperError as err:
            await safe_edit_text(status, fmt.friendly_error(err.title, err.reason, err.tip))
            return
        store.total_lens += 1
        rev = store.create_reverse_session(user.id, target_url, match_type, result)
        await safe_edit_text(
            status,
            fmt.format_reverse_results(result, match_type),
            reply_markup=kb.reverse_keyboard(rev.token, match_type),
        )
        return

    # ---- Reverse search mode switch ----
    if data.startswith("rev:"):
        _, token, match_type = data.split(":", 2)
        rev = store.get_reverse_session(token)
        if not rev:
            await query.answer("Reverse search session expired.", show_alert=True)
            return
        cached = rev.results.get(match_type)
        if cached is not None:
            await query.answer()
            await safe_edit_text(
                msg,
                fmt.format_reverse_results(cached, match_type),
                reply_markup=kb.reverse_keyboard(token, match_type),
            )
            return
        await query.answer(f"Loading {match_type} matches…")
        prefs = store.get_prefs(user.id)
        try:
            result = await scraper.reverse_search(
                rev.image_input,
                match=match_type,
                country=prefs["country"],
                language=prefs["language"],
            )
        except FriendlyScraperError as err:
            await chat.send_message(
                fmt.friendly_error(err.title, err.reason, err.tip), parse_mode=ParseMode.HTML
            )
            return
        rev.results[match_type] = result
        await safe_edit_text(
            msg,
            fmt.format_reverse_results(result, match_type),
            reply_markup=kb.reverse_keyboard(token, match_type),
        )
        return

    await query.answer()
