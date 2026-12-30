<div align="center">

<!-- Animated Hero Header -->
<img src="https://capsule-render.vercel.app/api?type=waving&color=0:0f172a,50:1d4ed8,100:06b6d4&height=210&section=header&text=Telegram%20Image%20Scraper%20Bot&fontSize=38&fontColor=ffffff&fontAlignY=38&animation=fadeIn&desc=High-Speed%20Image%20Discovery%20%E2%80%A2%20Google%20Lens%20%E2%80%A2%20OCR%20%E2%80%A2%20Render%20Docker&descSize=16&descAlignY=60" width="100%" alt="Telegram Image Scraper Bot Banner"/>

<!-- Animated Typing Tagline -->
<a href="#-command-suite">
  <img src="https://readme-typing-svg.demolab.com?font=JetBrains+Mono&weight=600&size=20&duration=2600&pause=900&color=38BDF8&center=true&vCenter=true&width=760&height=42&lines=Search+up+to+300+full-res+images+per+query+%F0%9F%96%BC;Every+filter%3A+size%2C+color%2C+type%2C+aspect%2C+format+%26+rights+%F0%9F%8E%9B;Instant+Google+Lens+reverse+search+%26+OCR+text+extraction+%F0%9F%94%AC;Albums%2C+favorites%2C+history+%26+one-click+Render+Docker+deploy+%F0%9F%90%B3" alt="Animated Feature Showcase" />
</a>

<p>
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.12"/>
  <img src="https://img.shields.io/badge/Telegram-Bot%20API-26A5E4?style=for-the-badge&logo=telegram&logoColor=white" alt="Telegram Bot API"/>
  <img src="https://img.shields.io/badge/Docker-Ready-2496ED?style=for-the-badge&logo=docker&logoColor=white" alt="Docker Ready"/>
  <img src="https://img.shields.io/badge/Render-Blueprint-46E3B7?style=for-the-badge&logo=render&logoColor=0f172a" alt="Render Ready"/>
  <img src="https://img.shields.io/badge/License-MIT-F59E0B?style=for-the-badge" alt="MIT License"/>
</p>

<p>
  <a href="#-highlights"><b>Highlights</b></a> •
  <a href="#-command-suite"><b>Commands</b></a> •
  <a href="#-architecture"><b>Architecture</b></a> •
  <a href="#-deploy-on-render"><b>Deploy</b></a> •
  <a href="#-configuration"><b>Configuration</b></a>
</p>

</div>

---

> [!IMPORTANT]
> Production-ready, modular Telegram bot featuring an interactive inline UI, concurrent album delivery, full Google Images filter controls, **Google Lens** reverse search, **OCR** text extraction, and a non-root **Render Docker** setup with built-in health checks and graceful shutdown.

---

## ✨ Highlights

<table>
  <tr>
    <td width="50%">
      <h3>🔎 Deep Image Search</h3>
      Browse up to <b>300 full-resolution images</b> across 3 pages per query with dimensions, file size, format, dominant color, licensing, creator credits, and direct source links.
    </td>
    <td width="50%">
      <h3>🎛 Interactive Filter Studio</h3>
      Configure and save personal defaults for <b>size</b>, <b>color</b>, <b>type</b>, <b>aspect ratio</b>, <b>format</b>, <b>usage rights</b>, <b>time period</b>, <b>SafeSearch</b>, and <b>site</b> — via inline buttons or inline command flags.
    </td>
  </tr>
  <tr>
    <td width="50%">
      <h3>🔬 Google Lens &amp; OCR</h3>
      Send any photo directly (or pass a URL) to run <b>exact page matching</b>, <b>visual similarity search</b>, or instant <b>OCR text extraction</b>.
    </td>
    <td width="50%">
      <h3>💎 Polished Telegram UX</h3>
      Styled with small caps, blockquotes, expandable metadata, spoilers, animated progress updates, <b>2–10 photo albums</b>, uncompressed file downloads, history, and favorites.
    </td>
  </tr>
</table>

> [!TIP]
> You don't even need a command to start — **send plain text** to search instantly, or **send any photo** directly to launch Google Lens reverse search!

---

## 🎮 Command Suite

| Command | Aliases | What It Does |
| :--- | :--- | :--- |
| `/start` | — | Launch the bot welcome card & quick-access menu |
| `/help [tab]` | — | Interactive categorized guide (`overview`, `search`, `lens`, `filters`) |
| `/search <query>` | `/img`, `/s` | Interactive image browser with pagination, list view & actions |
| `/album <query> [n]` | — | Fetch & send a Telegram media group (`2–10` photos) |
| `/suggest <text>` | `/auto` | Live autocomplete suggestions with clickable search buttons |
| `/details <id\|url>` | — | Full image metadata, resolution, license, credits & permalink |
| `/related <id\|url> [page]` | — | Browse up to 300 visually similar look-alike images |
| `/reverse <url> [mode]` | `/lens` | Google Lens reverse search (`exact` or `visual`) |
| `/ocr <url>` | — | Extract readable text from an image URL or replied photo |
| `/filters` | — | Open the interactive Filter Studio |
| `/resetfilters` | — | Restore all filters back to defaults |
| `/settings` | — | Toggle default mode (card/album), album size, spoilers & region |
| `/history` | — | Recent searches with one-tap re-run buttons |
| `/favorites` | — | Browse, open, or manage saved favorite images |
| `/status` | — | Uptime, request counters, cache hit rate & session pool health |
| `/clearcache` | — | Purge the in-memory scraper cache *(admin when `ADMIN_IDS` is set)* |

<details>
<summary><b>🎛 Inline Filter Flags — power-user syntax</b></summary>
<br/>

Append `key=value` flags right inside `/search` or `/album`:

```text
/search aurora borealis size=large color=green aspect=wide fmt=jpg time=month safe=active site=unsplash.com page=1
```

| Flag | Accepted Values |
| :--- | :--- |
| `size` | `any`, `large`, `medium`, `icon` |
| `color` | `any`, `color`, `grayscale`, `transparent`, `red`, `orange`, `yellow`, `green`, `teal`, `blue`, `purple`, `pink`, `white`, `gray`, `black`, `brown` |
| `type` | `any`, `face`, `photo`, `clipart`, `lineart`, `animated` |
| `aspect` | `any`, `tall`, `square`, `wide`, `panoramic` |
| `fmt` | `any`, `jpg`, `png`, `webp`, `gif`, `svg`, `bmp`, `ico`, `raw` |
| `rights` | `any`, `creative_commons`, `commercial` |
| `time` | `any`, `hour`, `day`, `week`, `month`, `year` |
| `safe` | `off`, `moderate`, `active` |
| `site` | Any domain (e.g., `nasa.gov`, `unsplash.com`) |
| `country` / `gl` | ISO-2 code (e.g., `US`, `IN`, `GB`, `DE`, `JP`) |
| `lang` / `hl` | ISO 639-1 code (e.g., `en`, `de`, `fr`, `es`, `ja`) |
| `page` | `1`, `2`, or `3` |

</details>

<details>
<summary><b>⌨️ Interactive Card Controls</b></summary>
<br/>

Every search result card gives you one-tap controls:
- <kbd>◀️ Prev</kbd> / <kbd>Next ▶️</kbd> — browse all 100 images on the current page
- <kbd>⏮ P1</kbd> / <kbd>P2 ⏭</kbd> — jump between Google pages (up to 300 images)
- <kbd>🧾 Details</kbd> — full metadata, licenses, credits & permalink
- <kbd>🔁 Similar</kbd> — launch a related-images search from that exact photo
- <kbd>☆ Save</kbd> — bookmark to your personal favorites list
- <kbd>🗂 Album ×5</kbd> — download & send a 5-image album starting at the current result
- <kbd>📋 List</kbd> — switch to a compact numbered link view
- <kbd>🔬 Lens</kbd> — run Google Lens reverse search on the current image
- <kbd>📎 File</kbd> — download & send the uncompressed original file

</details>

---

## 🏗 Architecture

```mermaid
flowchart LR
    U[Telegram User] -->|Commands / Text / Photo| BOT[Bot Handlers]
    BOT --> UI[Formatting & Keyboards]
    BOT --> STORE[(User Store & TTL Sessions)]
    BOT --> SVC[Async Scraper Service]
    SVC --> MEDIA[Media Fetcher & Pillow Normalizer]
    SVC --> CACHE[(LRU + TTL Response Cache)]
    SVC --> ENGINE[Images & Lens Scraper Engine]
    ENGINE --> GOOGLE[Google Images / Lens]
    HEALTH[Health Server /health] -.->|200 OK JSON| RENDER[Render Web Service]
```

<details>
<summary><b>📂 Clean Project Layout</b></summary>
<br/>

```text
├── bot/
│   ├── main.py              # Entrypoint, polling/webhook, graceful shutdown
│   ├── settings.py          # Typed environment configuration
│   ├── health.py            # Zero-dependency asyncio HTTP /health server
│   ├── ui/
│   │   ├── formatting.py    # Small caps, blockquotes, spoilers & templates
│   │   └── keyboards.py     # Safe inline keyboards (<=64B callback_data)
│   ├── services/
│   │   ├── scraper_service.py  # Concurrency-guarded async bridge & error mapper
│   │   ├── media.py         # Safe download & Pillow normalization
│   │   └── user_store.py    # Filters, prefs, history, favorites & rate limiter
│   └── handlers/
│       ├── common.py        # Auth, rate limits, inline flag parser, media senders
│       ├── start.py         # /start, /help, /status, /clearcache
│       ├── search.py        # /search, /album, /suggest & plain-text search
│       ├── inspect.py       # /details, /related, /reverse, /ocr & photo handler
│       ├── filters.py       # /filters, /resetfilters, /settings, /history, /favorites
│       └── callbacks.py     # Inline keyboard callback router
├── scraper/                 # Modular Google Images, Lens & browser session engine
├── Dockerfile               # Optimized non-root Python 3.12 + Xvfb + Camoufox image
├── render.yaml              # One-click Render Blueprint
├── requirements.txt         # Minimal runtime dependencies
├── .dockerignore
├── .env.example
└── LICENSE
```

</details>

---

## 🚀 Deploy on Render

> [!NOTE]
> The container ships with a built-in lightweight `GET /health` endpoint so it works cleanly as a **Render Web Service** in either **polling** mode (default) or **webhook** mode.

1. Push this project to a GitHub repository.
2. Open [Render](https://render.com) → **New** → **Blueprint** and select your repository *(auto-detects `render.yaml`)*.
3. Add your required secret:
   - `BOT_TOKEN` — token from [@BotFather](https://t.me/BotFather)
4. *(Optional)* Add `ALLOWED_USERS`, `ADMIN_IDS`, `GOOGLE_IMAGES_PROXY`, or `CAPSOLVER_API_KEY`.
5. Click **Apply** — Render builds the Docker image, verifies `/health`, and handles graceful shutdown via `SIGTERM`.

### 🐳 Run Locally with Docker

```bash
docker build -t telegram-image-bot .
docker run --rm -e BOT_TOKEN="your-bot-token" -p 10000:10000 telegram-image-bot
```

> [!WARNING]
> Never commit your `.env` file or real `BOT_TOKEN` to version control. Use `.env.example` as a template and configure secrets in your hosting dashboard.

---

## ⚙️ Configuration

| Variable | Required | Default | Description |
| :--- | :---: | :---: | :--- |
| `BOT_TOKEN` | ✅ | — | Telegram Bot API token from `@BotFather` |
| `PORT` | — | `10000` | Port for the health server or webhook listener |
| `ENABLE_HEALTH_SERVER` | — | `true` | Serve `GET /health` in polling mode |
| `USE_WEBHOOK` | — | `false` | Switch to webhook mode (`WEBHOOK_URL` / `RENDER_EXTERNAL_URL`) |
| `WEBHOOK_SECRET` | — | — | Optional secret token for webhook verification |
| `ALLOWED_USERS` | — | *(open)* | Comma-separated Telegram user IDs allowed to use the bot |
| `ADMIN_IDS` | — | *(open)* | Comma-separated admin user IDs for `/clearcache` |
| `GOOGLE_IMAGES_PROXY` | — | — | Sticky residential proxy (`{session}` & `{country}` supported) |
| `CAPSOLVER_API_KEY` | — | — | Optional CapSolver API key for automatic verification handling |
| `RATE_LIMIT_SECONDS` | — | `2.0` | Per-user cooldown between scrape requests |
| `MAX_CONCURRENT_SCRAPES` | — | `3` | Maximum parallel scraping jobs |
| `DEFAULT_COUNTRY` / `DEFAULT_LANGUAGE` | — | `US` / `en` | Default locale for search results |
| `DEFAULT_SAFE` | — | `moderate` | Default SafeSearch level (`off`, `moderate`, `active`) |
| `GOOGLE_SEARCH_MAX_IDENTITIES` | — | `2` | Max browser sessions kept live (tuned for Render RAM) |
| `LOG_LEVEL` | — | `INFO` | Logging verbosity (`DEBUG`, `INFO`, `WARNING`, `ERROR`) |

---

## 📜 License

Released under the **MIT License** — see [LICENSE](LICENSE) for details.

<div align="center">

<!-- Animated Footer Wave -->
<img src="https://capsule-render.vercel.app/api?type=waving&color=0:06b6d4,50:1d4ed8,100:0f172a&height=110&section=footer" width="100%" alt="Footer Wave"/>

<sub>Built with Python 3.12 • Telegram Bot API • Docker • Render</sub>

</div>

---

## 🆕 Inline mode, rich messages and progress

- **Inline search:** in @BotFather run `/setinline` once, then type `@YourBot sunset` in any chat. A cold search can take longer than Telegram waits; retype the query when the bot says it is still searching.
- **Command menu:** registered automatically at start-up. `botfather_commands.txt` holds the same list for `/setcommands`.
- **Rich messages (Bot API 10.3):** buttons sit inside the message. Refused payloads fall back to classic keyboards. Set `RICH_MESSAGES=false` if your users' Telegram apps are too old to show them.
- **Progress:** one message shows the real search stage and elapsed time.
