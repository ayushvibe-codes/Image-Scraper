FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT=10000 \
    HOME=/home/botuser

# Install system libs required by Camoufox (hardened Firefox) + Xvfb virtual display
RUN apt-get update && apt-get install -y --no-install-recommends \
        xvfb \
        libgtk-3-0 \
        libdbus-glib-1-2 \
        libxt6 \
        libx11-xcb1 \
        libasound2 \
        libpci3 \
        fonts-liberation \
        ca-certificates \
        curl \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --shell /bin/bash botuser

WORKDIR /app

# Install Python dependencies and fetch Camoufox browser binary as root,
# then grant ownership of its cache to botuser.
COPY requirements.txt /app/requirements.txt
RUN python -m pip install --upgrade pip \
    && python -m pip install -r /app/requirements.txt \
    && mkdir -p /home/botuser/.cache \
    && chown -R botuser:botuser /home/botuser

USER botuser

RUN python -m camoufox fetch

COPY --chown=botuser:botuser bot /app/bot
COPY --chown=botuser:botuser scraper /app/scraper
COPY --chown=botuser:botuser LICENSE /app/LICENSE

EXPOSE 10000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -fsS http://127.0.0.1:${PORT:-10000}/health || exit 1

STOPSIGNAL SIGTERM

CMD ["python", "-m", "bot.main"]
