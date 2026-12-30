"""Configuration for the Google Images scraper engine.

Every value can be overridden via environment variables; defaults are tuned
for Render's container memory/CPU limits.
"""
from __future__ import annotations

import os
import random
import string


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


# HTTP retry policy for plain-HTTP requests (autocomplete, downloads, etc.)
MAX_RETRIES = _env_int("SCRAPER_MAX_RETRIES", 3)
RETRY_BACKOFF = _env_float("SCRAPER_RETRY_BACKOFF", 1.5)

# Captcha solving (optional — CapSolver key)
CAPSOLVER_API_KEY = os.environ.get("CAPSOLVER_API_KEY", "").strip()
CAPSOLVER_APP_ID = os.environ.get("CAPSOLVER_APP_ID", "").strip()

# Sticky residential proxy (optional — comma-separated URLs supporting {session} and {country})
GOOGLE_IMAGES_PROXY = os.environ.get("GOOGLE_IMAGES_PROXY", "").strip()


def _pick_proxy(country: str = "us") -> str | None:
    choices = [p.strip() for p in GOOGLE_IMAGES_PROXY.split(",") if p.strip()]
    if not choices:
        return None
    session = "".join(random.choices(string.ascii_lowercase + string.digits, k=10))
    return (
        random.choice(choices)
        .replace("{session}", session)
        .replace("{country}", (country or "us").lower())
    )


def google_images_proxy() -> str | None:
    return _pick_proxy("us")


def google_search_mint_proxy() -> str | None:
    return _pick_proxy("us")


def google_lens_proxy(country: str | None = None) -> str | None:
    return _pick_proxy(country or "us")


def google_search_proxy() -> str | None:
    return None


def google_search_fallback_proxy() -> str | None:
    return _pick_proxy("us")


GOOGLE_SEARCH_DIRECT_COOLDOWN = _env_int("GOOGLE_SEARCH_DIRECT_COOLDOWN", 900)

# Reverse image search (Google Lens)
GOOGLE_LENS_MAX_IMAGE_BYTES = _env_int("GOOGLE_LENS_MAX_IMAGE_BYTES", 15 * 1024 * 1024)
GOOGLE_LENS_IMAGE_TIMEOUT = _env_int("GOOGLE_LENS_IMAGE_TIMEOUT", 25)
GOOGLE_LENS_IMAGE_PROXY_COUNTRY = "us" if GOOGLE_IMAGES_PROXY else None
GOOGLE_LENS_API_PROXY_COUNTRY = "us" if GOOGLE_IMAGES_PROXY else None

# Browser session pool ("identities") — tuned conservatively for Render RAM limits
GOOGLE_SEARCH_IDENTITY_QUOTA = None
GOOGLE_SEARCH_SPARE_AFTER = _env_int("GOOGLE_SEARCH_SPARE_AFTER", 10)
GOOGLE_SEARCH_MAX_IDENTITIES = _env_int("GOOGLE_SEARCH_MAX_IDENTITIES", 2)
GOOGLE_SEARCH_MIN_IDENTITIES = _env_int("GOOGLE_SEARCH_MIN_IDENTITIES", 0)
GOOGLE_SEARCH_PARALLEL_MINTS = _env_int("GOOGLE_SEARCH_PARALLEL_MINTS", 1)
GOOGLE_SEARCH_MIN_INTERVAL = _env_float("GOOGLE_SEARCH_MIN_INTERVAL", 0.35)
GOOGLE_SEARCH_ACQUIRE_TIMEOUT = _env_int("GOOGLE_SEARCH_ACQUIRE_TIMEOUT", 300)
GOOGLE_SEARCH_IDENTITY_TTL = _env_int("GOOGLE_SEARCH_IDENTITY_TTL", 1500)
GOOGLE_SEARCH_MINT_ATTEMPTS = _env_int("GOOGLE_SEARCH_MINT_ATTEMPTS", 4)
GOOGLE_SEARCH_MINT_COOLDOWN = _env_int("GOOGLE_SEARCH_MINT_COOLDOWN", 90)
GOOGLE_SEARCH_SOLVE_TIMEOUT = _env_int("GOOGLE_SEARCH_SOLVE_TIMEOUT", 180)
GOOGLE_SEARCH_SORRY_SOLVES = _env_int("GOOGLE_SEARCH_SORRY_SOLVES", 2)
