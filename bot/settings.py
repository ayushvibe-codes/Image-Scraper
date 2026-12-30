"""Centralized bot configuration loaded from environment variables."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
SCRAPER_DIR = BASE_DIR / "scraper"


def _parse_id_set(raw: str) -> frozenset[int]:
    ids: set[int] = set()
    for part in (raw or "").split(","):
        part = part.strip()
        if not part:
            continue
        try:
            ids.add(int(part))
        except ValueError:
            continue
    return frozenset(ids)


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name, "").strip().lower()
    if not raw:
        return default
    return raw in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class BotSettings:
    token: str
    port: int = 10000
    enable_health_server: bool = True
    webhook_url: str = ""
    webhook_secret: str = ""
    webhook_path: str = "/webhook"
    allowed_users: frozenset[int] = field(default_factory=frozenset)
    admin_ids: frozenset[int] = field(default_factory=frozenset)
    log_level: str = "INFO"
    default_country: str = "US"
    default_language: str = "en"
    default_safe: str = "moderate"
    default_album_size: int = 5
    max_album_size: int = 10
    rate_limit_seconds: float = 2.0
    max_concurrent_scrapes: int = 3
    search_timeout_seconds: int = 180
    image_download_timeout: int = 15
    max_telegram_photo_bytes: int = 9 * 1024 * 1024
    max_history_per_user: int = 15
    max_favorites_per_user: int = 50
    session_ttl_seconds: int = 3600
    data_dir: Path = BASE_DIR / "data"
    allow_plain_text_search: bool = True

    @classmethod
    def from_env(cls) -> "BotSettings":
        token = os.environ.get("BOT_TOKEN", "").strip()
        webhook_url = os.environ.get("WEBHOOK_URL", "").strip().rstrip("/")
        render_url = os.environ.get("RENDER_EXTERNAL_URL", "").strip().rstrip("/")
        use_webhook = _env_bool("USE_WEBHOOK", False)
        effective_webhook = webhook_url or (render_url if use_webhook else "")

        return cls(
            token=token,
            port=_env_int("PORT", 10000),
            enable_health_server=_env_bool("ENABLE_HEALTH_SERVER", True),
            webhook_url=effective_webhook,
            webhook_secret=os.environ.get("WEBHOOK_SECRET", "").strip(),
            webhook_path=os.environ.get("WEBHOOK_PATH", "/webhook").strip() or "/webhook",
            allowed_users=_parse_id_set(os.environ.get("ALLOWED_USERS", "")),
            admin_ids=_parse_id_set(os.environ.get("ADMIN_IDS", "")),
            log_level=os.environ.get("LOG_LEVEL", "INFO").strip().upper() or "INFO",
            default_country=(os.environ.get("DEFAULT_COUNTRY", "US").strip().upper() or "US")[:2],
            default_language=(os.environ.get("DEFAULT_LANGUAGE", "en").strip().lower() or "en")[:2],
            default_safe=os.environ.get("DEFAULT_SAFE", "moderate").strip().lower() or "moderate",
            default_album_size=max(2, min(10, _env_int("DEFAULT_ALBUM_SIZE", 5))),
            max_album_size=max(2, min(10, _env_int("MAX_ALBUM_SIZE", 10))),
            rate_limit_seconds=max(0.0, _env_float("RATE_LIMIT_SECONDS", 2.0)),
            max_concurrent_scrapes=max(1, min(8, _env_int("MAX_CONCURRENT_SCRAPES", 3))),
            search_timeout_seconds=max(30, _env_int("SEARCH_TIMEOUT_SECONDS", 180)),
            image_download_timeout=max(5, _env_int("IMAGE_DOWNLOAD_TIMEOUT", 15)),
            allow_plain_text_search=_env_bool("ALLOW_PLAIN_TEXT_SEARCH", True),
            data_dir=Path(os.environ.get("BOT_DATA_DIR", str(BASE_DIR / "data"))),
        )

    def is_user_allowed(self, user_id: int | None) -> bool:
        if not self.allowed_users:
            return True
        return user_id is not None and (user_id in self.allowed_users or user_id in self.admin_ids)

    def is_admin(self, user_id: int | None) -> bool:
        if not self.admin_ids:
            return True
        return user_id is not None and user_id in self.admin_ids
