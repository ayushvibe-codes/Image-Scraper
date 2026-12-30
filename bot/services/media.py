"""Safe image download and normalization for Telegram uploads."""
from __future__ import annotations

import asyncio
import io
import logging
from urllib.parse import urlparse

from curl_cffi import requests as curl_requests
from PIL import Image, ImageOps

logger = logging.getLogger(__name__)

# Telegram photo limits: sum(width + height) <= 10000, ratio <= 20, size <= 10 MB
MAX_DIM = 2560
MAX_PHOTO_BYTES = 9 * 1024 * 1024
MAX_DOWNLOAD = 20 * 1024 * 1024
MAX_PIXELS = 40_000_000
_slots = asyncio.Semaphore(3)  # caps decode RAM across all users
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def _download_and_prepare_sync(url: str, timeout: int = 15, as_document: bool = False) -> tuple[bytes, str] | None:
    if not url or not url.startswith(("http://", "https://")):
        return None
    parsed = urlparse(url)
    referer = f"{parsed.scheme}://{parsed.netloc}/" if parsed.netloc else None
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
    }
    if referer:
        headers["Referer"] = referer

    try:
        resp = curl_requests.get(
            url,
            headers=headers,
            timeout=timeout,
            impersonate="chrome",
            allow_redirects=True,
            stream=True,
        )
        try:
            if resp.status_code != 200:
                return None
            body = bytearray()
            for chunk in resp.iter_content():  # stop early on oversized files
                body += chunk
                if len(body) > MAX_DOWNLOAD:
                    return None
        finally:
            resp.close()
    except Exception as exc:
        logger.debug("Image fetch failed for %s: %s", url, exc)
        return None

    raw = bytes(body)
    if not raw:
        return None

    if as_document:
        ext = "jpg"
        ct = (resp.headers.get("content-type") or "").lower()
        if "png" in ct:
            ext = "png"
        elif "webp" in ct:
            ext = "webp"
        elif "gif" in ct:
            ext = "gif"
        return raw, f"image.{ext}"

    try:
        with Image.open(io.BytesIO(raw)) as img:
            if img.width * img.height > MAX_PIXELS:
                return None
            img.draft("RGB", (MAX_DIM, MAX_DIM))  # decode large JPEGs at reduced size
            img = ImageOps.exif_transpose(img)
            if img.mode in ("RGBA", "LA", "P"):
                background = Image.new("RGB", img.size, (255, 255, 255))
                if img.mode == "P":
                    img = img.convert("RGBA")
                alpha = img.split()[-1] if img.mode in ("RGBA", "LA") else None
                background.paste(img, mask=alpha)
                img = background
            elif img.mode != "RGB":
                img = img.convert("RGB")

            w, h = img.size
            if w < 10 or h < 10:
                return None
            ratio = max(w / h, h / w)
            if ratio > 19.0:
                return None

            if max(w, h) > MAX_DIM:
                img.thumbnail((MAX_DIM, MAX_DIM), Image.Resampling.LANCZOS)

            buf = io.BytesIO()
            quality = 88
            while quality >= 55:
                buf.seek(0)
                buf.truncate(0)
                img.save(buf, format="JPEG", quality=quality, optimize=True)
                if buf.tell() <= MAX_PHOTO_BYTES:
                    return buf.getvalue(), "image.jpg"
                quality -= 10
            return None
    except Exception as exc:
        logger.debug("Image normalize failed for %s: %s", url, exc)
        return None


async def fetch_image_bytes(
    url: str,
    timeout: int = 15,
    as_document: bool = False,
) -> tuple[bytes, str] | None:
    """Download and safely normalize an image URL in a worker thread."""
    async with _slots:
        return await asyncio.to_thread(_download_and_prepare_sync, url, timeout, as_document)
