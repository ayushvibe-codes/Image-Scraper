"""Start, Help, Status, and Admin cache handlers."""
from __future__ import annotations

import time

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from bot.handlers.common import ensure_access, get_ctx
from bot.ui import formatting as fmt
from bot.ui import keyboards as kb

_BOOT_TIME = time.time()


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await ensure_access(update, context):
        return
    _, store, _ = get_ctx(context)
    user = update.effective_user
    metrics = store.metrics()
    stats_line = (
        f"Searches: {metrics['total_searches']}  ·  "
        f"Lens: {metrics['total_lens']}  ·  "
        f"Uptime: {fmt.format_uptime(int(time.time() - _BOOT_TIME))}"
    )
    await update.effective_message.reply_text(
        fmt.welcome_message(user.first_name if user else "Explorer", stats_line=stats_line),
        parse_mode=ParseMode.HTML,
        reply_markup=kb.start_keyboard(),
        disable_web_page_preview=True,
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await ensure_access(update, context):
        return
    category = "overview"
    if context.args:
        arg = context.args[0].strip().lower()
        if arg in ("search", "lens", "filters", "overview"):
            category = arg
    await update.effective_message.reply_text(
        fmt.help_message(category),
        parse_mode=ParseMode.HTML,
        reply_markup=kb.help_keyboard(category),
        disable_web_page_preview=True,
    )


async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await ensure_access(update, context):
        return
    _, store, scraper = get_ctx(context)
    info = scraper.get_status()
    cache = info["cache"]
    pool = info["pool"]
    metrics = store.metrics()
    uptime = fmt.format_uptime(int(time.time() - _BOOT_TIME))

    proxy_badge = "🟢 Configured" if info["proxy_configured"] else "⚪ Direct"
    solver_badge = "🟢 Active" if info["capsolver_configured"] else "⚪ Disabled"

    lines = [
        f"📡 <b>{fmt.sc('bot & scraper status')}</b>",
        fmt.DIVIDER,
        fmt.quote(
            f"• {fmt.sc('uptime')}: <b>{uptime}</b>\n"
            f"• {fmt.sc('searches')}: <b>{metrics['total_searches']}</b>  ·  "
            f"{fmt.sc('lens')}: <b>{metrics['total_lens']}</b>\n"
            f"• {fmt.sc('active sessions')}: <b>{metrics['active_sessions']}</b>\n"
            f"• {fmt.sc('browser pool')}: <b>{pool['active_identities']}</b> live "
            f"(<i>{pool['minting']} minting</i>)\n"
            f"• {fmt.sc('cache')}: <b>{cache['entries']}/{cache['max_entries']}</b> "
            f"(<i>{cache['hit_rate']}% hit rate</i>)\n"
            f"• {fmt.sc('proxy')}: {proxy_badge}\n"
            f"• {fmt.sc('capsolver')}: {solver_badge}"
        ),
        fmt.THIN_DIVIDER,
        f"✨ {fmt.spoiler(fmt.esc('All systems operational.'))}",
    ]
    await update.effective_message.reply_text(
        "\n".join(lines),
        parse_mode=ParseMode.HTML,
        disable_web_page_preview=True,
    )


async def clearcache_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await ensure_access(update, context):
        return
    settings, _, scraper = get_ctx(context)
    user = update.effective_user
    if not settings.is_admin(user.id if user else None):
        await update.effective_message.reply_text(
            fmt.friendly_error("admin only", "Only bot administrators can clear the shared cache."),
            parse_mode=ParseMode.HTML,
        )
        return
    removed = scraper.clear_cache()
    await update.effective_message.reply_text(
        f"🧹 <b>{fmt.sc('cache cleared')}</b>\n"
        f"{fmt.THIN_DIVIDER}\n"
        f"{fmt.quote(f'Removed <b>{removed}</b> cached entries.')}",
        parse_mode=ParseMode.HTML,
    )
