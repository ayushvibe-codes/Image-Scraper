"""Minimal asyncio HTTP health-check server for Render Web Services."""
from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Callable

logger = logging.getLogger(__name__)


class HealthServer:
    """Tiny zero-dependency HTTP/1.1 server answering ``/`` and ``/health``."""

    def __init__(self, port: int, status_provider: Callable[[], dict] | None = None) -> None:
        self.port = port
        self._status_provider = status_provider
        self._server: asyncio.AbstractServer | None = None
        self._started_at = time.time()

    async def start(self) -> None:
        self._server = await asyncio.start_server(self._handle_client, "0.0.0.0", self.port)
        logger.info("Health server listening on 0.0.0.0:%d", self.port)

    async def stop(self) -> None:
        if self._server is not None:
            self._server.close()
            try:
                await asyncio.wait_for(self._server.wait_closed(), timeout=5.0)
            except asyncio.TimeoutError:
                pass
            self._server = None
            logger.info("Health server stopped")

    async def _handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            raw = await asyncio.wait_for(reader.readline(), timeout=5.0)
            if not raw:
                return
            parts = raw.decode("utf-8", errors="ignore").strip().split()
            method = parts[0] if parts else "GET"
            path = (parts[1].split("?", 1)[0] if len(parts) > 1 else "/").rstrip("/") or "/"

            # Consume remaining headers quickly
            while True:
                line = await asyncio.wait_for(reader.readline(), timeout=2.0)
                if not line or line in (b"\r\n", b"\n"):
                    break

            if path in ("/", "/health", "/healthz"):
                payload = {
                    "status": "ok",
                    "service": "telegram-image-scraper-bot",
                    "uptime_seconds": int(time.time() - self._started_at),
                }
                if self._status_provider:
                    try:
                        payload.update(self._status_provider())
                    except Exception:
                        pass
                body = json.dumps(payload).encode("utf-8")
                status_line = "HTTP/1.1 200 OK"
            else:
                body = b'{"error":"not found"}'
                status_line = "HTTP/1.1 404 Not Found"

            headers = (
                f"{status_line}\r\n"
                "Content-Type: application/json; charset=utf-8\r\n"
                f"Content-Length: {len(body)}\r\n"
                "Connection: close\r\n"
                "\r\n"
            ).encode("ascii")
            writer.write(headers)
            if method != "HEAD":
                writer.write(body)
            await writer.drain()
        except Exception:
            pass
        finally:
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass
