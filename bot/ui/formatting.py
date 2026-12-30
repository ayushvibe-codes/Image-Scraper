"""Telegram UI formatting helpers (HTML parse mode)."""
from __future__ import annotations

import html
from typing import Any

# Unicode small-caps mapping for A-Z / a-z
_SMALL_CAPS_MAP = str.maketrans(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ",
    "ᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘǫʀꜱᴛᴜᴠᴡxʏᴢᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘǫʀꜱᴛᴜᴠᴡxʏᴢ",
)

DIVIDER = "━━━━━━━━━━━━━━━━━━━━"
THIN_DIVIDER = "┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄"

PROGRESS_STEPS = {
    "connect": "⏳",
    "scrape": "🔎",
    "download": "📥",
    "upload": "📤",
    "done": "✅",
    "error": "⚠️",
}


def sc(text: str) -> str:
    """Convert ASCII letters to Unicode small caps."""
    return (text or "").translate(_SMALL_CAPS_MAP)


def esc(text: Any) -> str:
    """HTML-escape any value safely."""
    if text is None:
        return ""
    return html.escape(str(text), quote=False)


def esc_attr(text: Any) -> str:
    """HTML-escape attribute values (e.g. href URLs)."""
    if text is None:
        return ""
    return html.escape(str(text), quote=True)


def bold(text: str) -> str:
    return f"<b>{text}</b>"


def italic(text: str) -> str:
    return f"<i>{text}</i>"


def code(text: str) -> str:
    return f"<code>{esc(text)}</code>"


def spoiler(text: str) -> str:
    return f"<tg-spoiler>{text}</tg-spoiler>"


def quote(text: str, expandable: bool = False) -> str:
    if expandable:
        return f"<blockquote expandable>{text}</blockquote>"
    return f"<blockquote>{text}</blockquote>"


def link(label: str, url: str) -> str:
    return f'<a href="{esc_attr(url)}">{esc(label)}</a>'


def truncate(text: str, max_len: int = 120) -> str:
    text = " ".join((text or "").split())
    if len(text) <= max_len:
        return text
    return text[: max_len - 1].rstrip() + "…"


def format_number(value: int | None) -> str:
    if value is None:
        return "—"
    if value >= 1_000_000_000:
        return f"{value / 1_000_000_000:.1f}B"
    if value >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    if value >= 1_000:
        return f"{value / 1_000:.1f}K"
    return str(value)


def format_uptime(seconds: int) -> str:
    seconds = max(0, int(seconds))
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    if not parts or secs:
        parts.append(f"{secs}s")
    return " ".join(parts)


def status_progress(stage: str, title: str, detail: str = "") -> str:
    icon = PROGRESS_STEPS.get(stage, "⏳")
    lines = [f"{icon} <b>{sc(title)}</b>"]
    if detail:
        lines.append(quote(esc(detail)))
    return "\n".join(lines)


def friendly_error(title: str, reason: str, tip: str = "") -> str:
    lines = [
        f"⚠️ <b>{sc(title)}</b>",
        THIN_DIVIDER,
        quote(esc(reason)),
    ]
    if tip:
        lines.append(f"💡 {spoiler(esc(tip))}")
    return "\n".join(lines)


def format_active_filters(filters: dict[str, Any]) -> str:
    labels = [
        ("size", "ꜱɪᴢᴇ"),
        ("color", "ᴄᴏʟᴏʀ"),
        ("image_type", "ᴛʏᴘᴇ"),
        ("aspect_ratio", "ᴀꜱᴘᴇᴄᴛ"),
        ("file_type", "ꜰᴏʀᴍᴀᴛ"),
        ("usage_rights", "ʀɪɢʜᴛꜱ"),
        ("time_period", "ᴛɪᴍᴇ"),
        ("safe", "ꜱᴀꜰᴇ"),
        ("site", "ꜱɪᴛᴇ"),
        ("country", "ᴄᴏᴜɴᴛʀʏ"),
        ("language", "ʟᴀɴɢ"),
        ("location", "ʟᴏᴄ"),
    ]
    active = []
    for key, label in labels:
        val = filters.get(key)
        if val and val not in ("any",):
            active.append(f"• {label}: <b>{esc(val)}</b>")
    return "\n".join(active) if active else f"<i>{sc('no active filters — using defaults')}</i>"


def welcome_message(user_name: str, stats_line: str = "") -> str:
    name = esc(user_name or "Explorer")
    parts = [
        f"🖼 <b>{sc('google images scraper bot')}</b>",
        DIVIDER,
        quote(
            f"Welcome, <b>{name}</b>!\n"
            f"Search up to <b>300 full-resolution images</b> per query with every Google filter, "
            f"instant autocomplete, related look-alikes, and <b>Google Lens</b> reverse search."
        ),
        f"⚡ <b>{sc('quick start')}</b>",
        "• Send any keyword directly to search\n"
        "• Use <code>/album query</code> for multi-photo batches\n"
        "• Send any <b>photo</b> for reverse image search\n"
        "• Type my @username and a query in any chat\n"
        "• Open <code>/filters</code> to customize results",
    ]
    if stats_line:
        parts.append(THIN_DIVIDER)
        parts.append(spoiler(esc(stats_line)))
    return "\n\n".join(parts)


def help_message(category: str = "overview") -> str:
    if category == "search":
        return "\n".join([
            f"🔎 <b>{sc('help · search & discovery')}</b>",
            DIVIDER,
            quote(
                "<b>/search</b> <code>&lt;query&gt;</code>  <i>(aliases: /img, /s)</i>\n"
                "Search Google Images with pagination (up to 300 images).\n\n"
                "<b>/album</b> <code>&lt;query&gt; [2-10]</code>\n"
                "Send a clean Telegram photo album directly.\n\n"
                "<b>/suggest</b> <code>&lt;partial&gt;</code>  <i>(alias: /auto)</i>\n"
                "Instant Google Images search suggestions.\n\n"
                "<b>Quick Tip:</b> Just send plain text to search immediately!"
            ),
            THIN_DIVIDER,
            f"🎛 <b>{sc('inline filter flags')}</b>",
            quote(
                "<code>/search aurora size=large color=green aspect=wide fmt=jpg time=month</code>\n"
                "Supported flags: <code>size</code>, <code>color</code>, <code>type</code>, "
                "<code>aspect</code>, <code>fmt</code>, <code>rights</code>, <code>time</code>, "
                "<code>safe</code>, <code>site</code>, <code>country</code>, <code>lang</code>, <code>page</code>",
                expandable=True,
            ),
        ])

    if category == "lens":
        return "\n".join([
            f"🔬 <b>{sc('help · inspect & lens')}</b>",
            DIVIDER,
            quote(
                "<b>/details</b> <code>&lt;id | google_link&gt;</code>\n"
                "Full metadata, dimensions, file size, license, credits & prices.\n\n"
                "<b>/related</b> <code>&lt;id | google_link&gt; [page]</code>\n"
                "Browse up to 300 visually similar images.\n\n"
                "<b>/reverse</b> <code>&lt;url&gt;</code>  <i>(alias: /lens)</i>\n"
                "Find exact source pages or visual matches for any image.\n\n"
                "<b>/ocr</b> <code>&lt;url&gt;</code>\n"
                "Extract text from an image URL or replied photo."
            ),
            THIN_DIVIDER,
            f"💡 {spoiler(esc('Send a photo directly or reply /reverse or /ocr to any image!'))}",
        ])

    if category == "filters":
        return "\n".join([
            f"🎛 <b>{sc('help · filters & library')}</b>",
            DIVIDER,
            quote(
                "<b>/filters</b> — Interactive filter studio (size, color, type, aspect, format, rights, time, safe, site)\n"
                "<b>/resetfilters</b> — Clear all active filters\n"
                "<b>/settings</b> — Delivery mode, album size, region & spoilers\n"
                "<b>/history</b> — Recent searches with 1-tap re-run\n"
                "<b>/favorites</b> — Saved images collection\n"
                "<b>/status</b> — Bot uptime, cache & session health\n"
                "<b>/clearcache</b> — Purge cached scraper responses"
            ),
            THIN_DIVIDER,
            f"🔒 {spoiler(esc('Preferences persist per user during runtime.'))}",
        ])

    return "\n".join([
        f"📚 <b>{sc('command guide')}</b>",
        DIVIDER,
        quote(
            "<b>Core Search</b>\n"
            "• <code>/search &lt;query&gt;</code> — Interactive image browser\n"
            "• <code>/album &lt;query&gt; [n]</code> — Send 2–10 images at once\n"
            "• <code>/suggest &lt;text&gt;</code> — Live autocomplete\n\n"
            "<b>Inspect &amp; Google Lens</b>\n"
            "• <code>/details &lt;id|url&gt;</code> — Full image metadata\n"
            "• <code>/related &lt;id|url&gt;</code> — Similar images\n"
            "• <code>/reverse &lt;url&gt;</code> — Reverse image search\n"
            "• <code>/ocr &lt;url&gt;</code> — Extract text from image\n\n"
            "<b>Filters &amp; System</b>\n"
            "• <code>/filters</code> · <code>/resetfilters</code> · <code>/settings</code>\n"
            "• <code>/history</code> · <code>/favorites</code> · <code>/status</code>"
        ),
        THIN_DIVIDER,
        f"👇 <i>{sc('tap a category below for examples & tips')}</i>",
    ])


def format_image_caption(
    image: dict[str, Any],
    index: int,
    total_on_page: int,
    query: str = "",
    page: int = 1,
    has_next_page: bool = False,
    show_spoilers: bool = True,
    mode_label: str = "search",
) -> str:
    """Format a compact, visually rich Telegram caption (<= 1024 chars)."""
    title = truncate(image.get("title") or "Untitled image", 90)
    source = image.get("source") or {}
    source_name = source.get("name") or source.get("domain") or "Unknown source"
    page_link = source.get("page_link") or ""
    direct_link = image.get("link") or ""

    # Resolution & metadata chips
    meta_parts = []
    w, h = image.get("width"), image.get("height")
    if w and h:
        meta_parts.append(f"{w}×{h}")
    if image.get("format"):
        meta_parts.append(str(image["format"]).upper())
    if image.get("file_size"):
        meta_parts.append(str(image["file_size"]))
    meta_line = " • ".join(meta_parts) if meta_parts else "Full resolution"

    header = f"🖼 <b>{sc(mode_label)}</b>  <code>{index + 1}/{total_on_page}</code>"
    if page > 1 or has_next_page:
        header += f"  ·  <i>{sc(f'page {page}')}</i>"

    lines = [header]
    if query:
        lines.append(f"🔎 <b>{esc(truncate(query, 60))}</b>")
    lines.append(THIN_DIVIDER)

    body_lines = [f"<b>{esc(title)}</b>", f"📐 {esc(meta_line)}"]

    if page_link:
        body_lines.append(f"🌐 {link(truncate(source_name, 38), page_link)}")
    else:
        body_lines.append(f"🌐 {esc(truncate(source_name, 38))}")

    badges = []
    if image.get("is_licensable"):
        badges.append("🏷 Licensable")
    if image.get("is_product"):
        price = (image.get("price") or {}).get("display") or (image.get("product") or {}).get("price")
        badges.append(f"🛒 {price}" if price else "🛒 Product")
    if image.get("dominant_color"):
        badges.append(f"🎨 {image['dominant_color']}")
    if badges:
        body_lines.append(" · ".join(esc(b) for b in badges))

    lines.append(quote("\n".join(body_lines)))

    if show_spoilers and (image.get("id") or direct_link):
        extra = []
        if image.get("id"):
            extra.append(f"ID: {image['id']}")
        credits_info = image.get("credits") or {}
        if credits_info.get("credit_line"):
            extra.append(f"Credit: {truncate(credits_info['credit_line'], 35)}")
        if extra:
            lines.append(f"ℹ️ {spoiler(esc(' | '.join(extra)))}")

    text = "\n".join(lines)
    if len(text) > 1020:
        text = text[:1017] + "…"
    return text


def format_details_card(details: dict[str, Any]) -> str:
    """Format a comprehensive /details card."""
    title = truncate(details.get("title") or "Untitled image", 140)
    source = details.get("source") or {}
    source_name = source.get("name") or source.get("domain") or "Unknown"
    page_link = source.get("page_link") or ""
    direct_link = details.get("link") or ""
    google_link = details.get("google_link") or ""

    meta = []
    if details.get("width") and details.get("height"):
        meta.append(f"• {sc('resolution')}: <b>{details['width']}×{details['height']}</b>")
    if details.get("format"):
        meta.append(f"• {sc('format')}: <b>{esc(str(details['format']).upper())}</b>")
    if details.get("file_size"):
        meta.append(f"• {sc('file size')}: <b>{esc(details['file_size'])}</b>")
    if details.get("dominant_color"):
        meta.append(f"• {sc('color')}: <b>{esc(details['dominant_color'])}</b>")
    if details.get("is_licensable"):
        lic = details.get("license") or {}
        prov = lic.get("provider") or "Yes"
        meta.append(f"• {sc('license')}: <b>{esc(prov)}</b>")
    credits_info = details.get("credits") or {}
    if credits_info.get("credit_line"):
        meta.append(f"• {sc('credit')}: {esc(truncate(credits_info['credit_line'], 60))}")
    if credits_info.get("creators"):
        meta.append(f"• {sc('creators')}: {esc(', '.join(str(c) for c in credits_info['creators'][:3]))}")

    related_count = details.get("related_images_count") or len(details.get("related_images") or [])
    if related_count:
        meta.append(f"• {sc('related')}: <b>{related_count}</b> similar images")

    lines = [
        f"🧾 <b>{sc('image details')}</b>",
        DIVIDER,
        quote(f"<b>{esc(title)}</b>\n\n" + "\n".join(meta or ["• No extended specs available."])),
    ]

    links = []
    if direct_link:
        links.append(f"🔗 {link('Full Image', direct_link)}")
    if page_link:
        links.append(f"🌐 {link(truncate(source_name, 30), page_link)}")
    if google_link:
        links.append(f"🧭 {link('Google Permalink', google_link)}")
    if links:
        lines.append("  ·  ".join(links))

    if details.get("id"):
        lines.append(THIN_DIVIDER)
        lines.append(f"🔑 {sc('id')}: {spoiler(esc(details['id']))}")

    return "\n".join(lines)


def format_grid_list(
    images: list[dict[str, Any]],
    query: str,
    page: int,
    start_idx: int,
    total_results: int | None = None,
    count_shown: int = 8,
) -> str:
    chunk = images[start_idx : start_idx + count_shown]
    header = f"📋 <b>{sc('results list')}</b>  ·  <i>{sc(f'page {page}')}</i>"
    lines = [header, f"🔎 <b>{esc(truncate(query, 55))}</b>"]
    if total_results:
        lines.append(f"📊 {sc('approx total')}: <b>{format_number(total_results)}</b>")
    lines.append(THIN_DIVIDER)

    rows = []
    for offset, img in enumerate(chunk, start=start_idx + 1):
        t = truncate(img.get("title") or "Untitled", 44)
        w, h = img.get("width"), img.get("height")
        dims = f" <i>({w}×{h})</i>" if w and h else ""
        href = img.get("link") or (img.get("source") or {}).get("page_link") or ""
        if href:
            rows.append(f"<b>{offset}.</b> {link(t, href)}{dims}")
        else:
            rows.append(f"<b>{offset}.</b> {esc(t)}{dims}")

    lines.append(quote("\n".join(rows) if rows else "No items on this slice."))
    return "\n".join(lines)


def format_reverse_results(result: dict[str, Any], match_type: str) -> str:
    matches = result.get("matches") or []
    header = (
        f"🔬 <b>{sc('google lens')}</b>  ·  "
        f"<i>{sc('exact matches' if match_type == 'exact' else 'visual matches')}</i>"
    )
    lines = [header, DIVIDER]
    if not matches:
        lines.append(quote("No matches found for this image. Try switching between Exact and Visual mode."))
        return "\n".join(lines)

    info = result.get("image") or {}
    if info.get("width") and info.get("height"):
        lines.append(f"📐 {sc('input')}: <b>{info['width']}×{info['height']}</b>  ·  "
                     f"<b>{len(matches)}</b> {sc('matches')}")
    else:
        lines.append(f"📊 <b>{len(matches)}</b> {sc('matches found')}")

    rows = []
    for i, item in enumerate(matches[:10], start=1):
        title = truncate(item.get("title") or item.get("domain") or "Match", 52)
        href = item.get("link") or ""
        domain = item.get("domain") or (item.get("source") or "")
        extra = ""
        price = item.get("price")
        if isinstance(price, dict) and price.get("display"):
            extra = f" · <b>{esc(price['display'])}</b>"
        elif isinstance(price, str) and price:
            extra = f" · <b>{esc(price)}</b>"
        suffix = f" <i>({esc(truncate(str(domain), 24))})</i>" if domain else ""
        if href:
            rows.append(f"<b>{i}.</b> {link(title, href)}{suffix}{extra}")
        else:
            rows.append(f"<b>{i}.</b> {esc(title)}{suffix}{extra}")

    lines.append(quote("\n".join(rows), expandable=len(matches) > 5))
    return "\n".join(lines)
