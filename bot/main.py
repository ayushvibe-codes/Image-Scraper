"""Application entrypoint for the Telegram Google Images Scraper Bot.

Supports both:
  * Polling mode + lightweight HTTP health server (default — great for Render)
  * Webhook mode (set WEBHOOK_URL or USE_WEBHOOK=true on Render)
"""
from __future__ import annotations

import logging
import signal
import sys
from pathlib import Path

from telegram import BotCommand, Update
from telegram.constants import ParseMode
from telegram.request import HTTPXRequest
from telegram.ext import (
    Application,
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    InlineQueryHandler,
    MessageHandler,
    filters,
)

# Ensure project root is importable when invoked directly
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from bot.handlers.callbacks import callback_router  # noqa: E402
from bot.handlers.filters import (  # noqa: E402
    favorites_command,
    filters_command,
    history_command,
    resetfilters_command,
    settings_command,
)
from bot.handlers.inline import inline_query_handler  # noqa: E402
from bot.handlers.inspect import (  # noqa: E402
    details_command,
    ocr_command,
    photo_reverse_handler,
    related_command,
    reverse_command,
)
from bot.handlers.search import (  # noqa: E402
    album_command,
    plain_text_search,
    search_command,
    suggest_command,
)
from bot.handlers.start import (  # noqa: E402
    clearcache_command,
    help_command,
    start_command,
    status_command,
)
from bot.health import HealthServer  # noqa: E402
from bot.services.scraper_service import ScraperService  # noqa: E402
from bot.services.user_store import UserStore  # noqa: E402
from bot.settings import BotSettings  # noqa: E402
from bot.ui import formatting as fmt  # noqa: E402
from bot.ui.rich import RichBot  # noqa: E402

logger = logging.getLogger(__name__)

# (command, description); order is the order of the Telegram menu
_MENU = [
    ("start", "launch and quick menu"),
    ("help", "command guide"),
    ("search", "search images"),
    ("img", "short for search"),
    ("s", "short for search"),
    ("album", "send images as album"),
    ("suggest", "search suggestions"),
    ("auto", "short for suggest"),
    ("reverse", "reverse image search"),
    ("lens", "short for reverse"),
    ("ocr", "read text in image"),
    ("details", "image information"),
    ("related", "similar images"),
    ("filters", "choose search filters"),
    ("resetfilters", "clear filters"),
    ("settings", "your preferences"),
    ("history", "recent searches"),
    ("favorites", "saved images"),
    ("status", "bot health"),
    ("clearcache", "clear cache (admin)"),
]
BOT_COMMANDS = [BotCommand(name, fmt.sc(text)) for name, text in _MENU]


def _configure_logging(level_name: str) -> None:
    level = getattr(logging, level_name, logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        stream=sys.stdout,
    )
    # Reduce noisy HTTP polling logs
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("telegram.ext").setLevel(logging.INFO)


async def global_error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.exception("Unhandled exception while handling update: %s", context.error)
    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text(
                fmt.friendly_error(
                    "unexpected issue",
                    "Something went wrong while processing that request. Please try again.",
                ),
                parse_mode=ParseMode.HTML,
            )
        except Exception:
            pass


async def _post_init(application: Application) -> None:
    try:
        await application.bot.set_my_commands(BOT_COMMANDS)
        logger.info("Registered %d bot commands", len(BOT_COMMANDS))
    except Exception as exc:
        logger.warning("Failed to register bot commands: %s", exc)

    health: HealthServer | None = application.bot_data.get("health_server")
    if health is not None:
        await health.start()


async def _post_shutdown(application: Application) -> None:
    health: HealthServer | None = application.bot_data.get("health_server")
    if health is not None:
        await health.stop()

    scraper: ScraperService | None = application.bot_data.get("scraper")
    if scraper is not None:
        scraper.shutdown()
    logger.info("Shutdown complete.")


def build_application(settings: BotSettings) -> Application:
    store = UserStore(settings)
    scraper = ScraperService(settings)

    app = (
        ApplicationBuilder()
        .bot(RichBot(
            settings.token,
            request=HTTPXRequest(connection_pool_size=32, pool_timeout=20),
            get_updates_request=HTTPXRequest(connection_pool_size=1),
        ))
        .post_init(_post_init)
        .post_shutdown(_post_shutdown)
        .concurrent_updates(64)
        .build()
    )

    app.bot_data["settings"] = settings
    app.bot_data["store"] = store
    app.bot_data["scraper"] = scraper

    if settings.enable_health_server and not settings.webhook_url:
        app.bot_data["health_server"] = HealthServer(
            port=settings.port,
            status_provider=lambda: {
                "bot": store.metrics(),
                "scraper": scraper.get_status(),
            },
        )

    # Core commands
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("status", status_command))
    app.add_handler(CommandHandler("clearcache", clearcache_command))

    # Search commands
    app.add_handler(CommandHandler(["search", "img", "s"], search_command))
    app.add_handler(CommandHandler("album", album_command))
    app.add_handler(CommandHandler(["suggest", "auto"], suggest_command))

    # Inspect & Lens commands
    app.add_handler(CommandHandler("details", details_command))
    app.add_handler(CommandHandler("related", related_command))
    app.add_handler(CommandHandler(["reverse", "lens"], reverse_command))
    app.add_handler(CommandHandler("ocr", ocr_command))

    # Filters & library commands
    app.add_handler(CommandHandler("filters", filters_command))
    app.add_handler(CommandHandler("resetfilters", resetfilters_command))
    app.add_handler(CommandHandler("settings", settings_command))
    app.add_handler(CommandHandler("history", history_command))
    app.add_handler(CommandHandler("favorites", favorites_command))

    # Inline mode
    app.add_handler(InlineQueryHandler(inline_query_handler))

    # Inline keyboards
    app.add_handler(CallbackQueryHandler(callback_router))

    # Direct photo/image document reverse search
    app.add_handler(MessageHandler((filters.PHOTO | filters.Document.IMAGE) & ~filters.VIA_BOT, photo_reverse_handler))

    # Plain-text quick search
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.VIA_BOT, plain_text_search))

    app.add_error_handler(global_error_handler)
    return app


def main() -> None:
    settings = BotSettings.from_env()
    _configure_logging(settings.log_level)

    if not settings.token:
        logger.error("BOT_TOKEN environment variable is required. See .env.example.")
        sys.exit(1)

    app = build_application(settings)
    stop_signals = (signal.SIGINT, signal.SIGTERM)

    if settings.webhook_url:
        url_path = settings.webhook_path.lstrip("/")
        webhook_full = f"{settings.webhook_url}/{url_path}"
        logger.info("Starting bot in WEBHOOK mode on port %d -> %s", settings.port, webhook_full)
        app.run_webhook(
            listen="0.0.0.0",
            port=settings.port,
            url_path=url_path,
            webhook_url=webhook_full,
            secret_token=settings.webhook_secret or None,
            drop_pending_updates=True,
            allowed_updates=Update.ALL_TYPES,
            stop_signals=stop_signals,
        )
    else:
        logger.info("Starting bot in POLLING mode (health server=%s, port=%d)", settings.enable_health_server, settings.port)
        app.run_polling(
            drop_pending_updates=True,
            allowed_updates=Update.ALL_TYPES,
            stop_signals=stop_signals,
        )


if __name__ == "__main__":
    main()
