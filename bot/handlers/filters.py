"""Filters, Settings, History, and Favorites command handlers."""
from __future__ import annotations

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from bot.handlers.common import ensure_access, get_ctx
from bot.ui import formatting as fmt
from bot.ui import keyboards as kb


def render_filters_panel(user_id: int, filters: dict) -> tuple[str, object]:
    text = "\n".join([
        f"🎛 <b>{fmt.sc('search filters studio')}</b>",
        fmt.DIVIDER,
        fmt.quote(fmt.format_active_filters(filters)),
        fmt.THIN_DIVIDER,
        f"👇 <i>{fmt.sc('tap any category below to customize')}</i>",
    ])
    return text, kb.filters_menu_keyboard(filters)


def render_settings_panel(prefs: dict) -> tuple[str, object]:
    text = "\n".join([
        f"⚙️ <b>{fmt.sc('preferences')}</b>",
        fmt.DIVIDER,
        fmt.quote(
            f"• {fmt.sc('default mode')}: <b>{fmt.esc(prefs.get('default_mode', 'card').upper())}</b>\n"
            f"• {fmt.sc('album size')}: <b>{prefs.get('album_size', 5)} photos</b>\n"
            f"• {fmt.sc('metadata spoilers')}: <b>{'ON' if prefs.get('show_spoilers', True) else 'OFF'}</b>\n"
            f"• {fmt.sc('region / language')}: <b>{fmt.esc(prefs.get('country', 'US'))} / {fmt.esc(prefs.get('language', 'en').upper())}</b>"
        ),
        fmt.THIN_DIVIDER,
        f"👇 <i>{fmt.sc('tap a button to toggle')}</i>",
    ])
    return text, kb.settings_keyboard(prefs)


async def filters_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await ensure_access(update, context):
        return
    _, store, _ = get_ctx(context)
    user_id = update.effective_user.id
    text, markup = render_filters_panel(user_id, store.get_filters(user_id))
    await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=markup)


async def resetfilters_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await ensure_access(update, context):
        return
    _, store, _ = get_ctx(context)
    user_id = update.effective_user.id
    filters = store.reset_filters(user_id)
    text, markup = render_filters_panel(user_id, filters)
    await update.effective_message.reply_text(
        f"🔄 <b>{fmt.sc('filters reset to defaults')}</b>\n\n{text}",
        parse_mode=ParseMode.HTML,
        reply_markup=markup,
    )


async def settings_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await ensure_access(update, context):
        return
    _, store, _ = get_ctx(context)
    prefs = store.get_prefs(update.effective_user.id)
    text, markup = render_settings_panel(prefs)
    await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=markup)


async def history_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await ensure_access(update, context):
        return
    _, store, _ = get_ctx(context)
    items = store.get_history(update.effective_user.id)
    if not items:
        await update.effective_message.reply_text(
            f"🕘 <b>{fmt.sc('search history')}</b>\n{fmt.DIVIDER}\n"
            f"{fmt.quote('No searches yet. Send any keyword or /search to begin!')}",
            parse_mode=ParseMode.HTML,
        )
        return
    text = (
        f"🕘 <b>{fmt.sc('recent searches')}</b>  <code>{len(items)}</code>\n"
        f"{fmt.DIVIDER}\n"
        f"{fmt.quote('Tap any query below to re-run it instantly:')}"
    )
    await update.effective_message.reply_text(
        text,
        parse_mode=ParseMode.HTML,
        reply_markup=kb.history_keyboard(items),
    )


async def favorites_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await ensure_access(update, context):
        return
    _, store, _ = get_ctx(context)
    items = store.get_favorites(update.effective_user.id)
    if not items:
        await update.effective_message.reply_text(
            f"⭐ <b>{fmt.sc('saved favorites')}</b>\n{fmt.DIVIDER}\n"
            f"{fmt.quote('No saved images yet. Tap ☆ Save under any search result!')}",
            parse_mode=ParseMode.HTML,
        )
        return
    text = (
        f"⭐ <b>{fmt.sc('saved favorites')}</b>  <code>{len(items)}</code>\n"
        f"{fmt.DIVIDER}\n"
        f"{fmt.quote('Select an image to view or tap ✖ to remove:')}"
    )
    await update.effective_message.reply_text(
        text,
        parse_mode=ParseMode.HTML,
        reply_markup=kb.favorites_keyboard(items, page=0),
    )
