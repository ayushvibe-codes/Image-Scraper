"""Inline keyboard builders for the Telegram Image Scraper Bot."""
from __future__ import annotations

from typing import Any

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

# Telegram offers three button colours; anything else stays neutral.
_PRIMARY = ("nav:", "pg:", "list:", "hist:run", "sug:", "fav:open", "rev:", "det:", "rel:", "lens:")
_SUCCESS = ("alb:", "doc:", "fav:t:")
_DANGER = ("flt:reset", "hist:clear", "fav:clear", "fav:del")


def _style(button: InlineKeyboardButton) -> str | None:
    data = button.callback_data or ""
    if data.startswith(_DANGER):
        return "danger"  # red: removes something
    if data.startswith(_SUCCESS) or button.text.startswith("✅"):
        return "success"  # green: save, download, currently selected
    if data.startswith(_PRIMARY) or button.switch_inline_query_current_chat is not None:
        return "primary"  # blue: browse and search
    return None


def _markup(rows: list[list[InlineKeyboardButton]]) -> InlineKeyboardMarkup:
    styled = []
    for row in rows:
        styled.append([])
        for button in row:
            style = _style(button)
            if style:
                button = InlineKeyboardButton(**{**button.to_dict(), "style": style})
            styled[-1].append(button)
    return InlineKeyboardMarkup(styled)


# Available filter choices aligned with Google's Tools menu
FILTER_OPTIONS: dict[str, list[tuple[str, str]]] = {
    "size": [
        ("Any", "any"),
        ("Large", "large"),
        ("Medium", "medium"),
        ("Icon", "icon"),
    ],
    "color": [
        ("Any", "any"),
        ("Color", "color"),
        ("B&W", "grayscale"),
        ("Transparent", "transparent"),
        ("Red", "red"),
        ("Orange", "orange"),
        ("Yellow", "yellow"),
        ("Green", "green"),
        ("Teal", "teal"),
        ("Blue", "blue"),
        ("Purple", "purple"),
        ("Pink", "pink"),
        ("White", "white"),
        ("Gray", "gray"),
        ("Black", "black"),
        ("Brown", "brown"),
    ],
    "image_type": [
        ("Any", "any"),
        ("Photo", "photo"),
        ("Face", "face"),
        ("Clipart", "clipart"),
        ("Line Art", "lineart"),
        ("GIF / Anim", "animated"),
    ],
    "aspect_ratio": [
        ("Any", "any"),
        ("Tall", "tall"),
        ("Square", "square"),
        ("Wide", "wide"),
        ("Panoramic", "panoramic"),
    ],
    "file_type": [
        ("Any", "any"),
        ("JPG", "jpg"),
        ("PNG", "png"),
        ("WEBP", "webp"),
        ("GIF", "gif"),
        ("SVG", "svg"),
        ("BMP", "bmp"),
        ("ICO", "ico"),
        ("RAW", "raw"),
    ],
    "usage_rights": [
        ("Any", "any"),
        ("Creative Commons", "creative_commons"),
        ("Commercial", "commercial"),
    ],
    "time_period": [
        ("Any", "any"),
        ("Past Hour", "hour"),
        ("Past 24h", "day"),
        ("Past Week", "week"),
        ("Past Month", "month"),
        ("Past Year", "year"),
    ],
    "safe": [
        ("Moderate", "moderate"),
        ("Active (Strict)", "active"),
        ("Off", "off"),
    ],
}

FILTER_LABELS: dict[str, str] = {
    "size": "📐 Size",
    "color": "🎨 Color",
    "image_type": "🖼 Type",
    "aspect_ratio": "↔️ Aspect",
    "file_type": "📄 Format",
    "usage_rights": "🏷 Rights",
    "time_period": "🕒 Time",
    "safe": "🛡 SafeSearch",
}


def start_keyboard() -> InlineKeyboardMarkup:
    return _markup([
        [
            InlineKeyboardButton("🔎 Search Guide", callback_data="help:search"),
            InlineKeyboardButton("🎛 Filters", callback_data="flt:menu"),
        ],
        [
            InlineKeyboardButton("🔬 Lens / Reverse", callback_data="help:lens"),
            InlineKeyboardButton("⚙️ Settings", callback_data="set:menu"),
        ],
        [
            InlineKeyboardButton("🕘 History", callback_data="hist:list"),
            InlineKeyboardButton("⭐ Favorites", callback_data="fav:list:0"),
        ],
        [InlineKeyboardButton("🖼 Inline Search", switch_inline_query_current_chat="")],
    ])


def help_keyboard(active: str = "overview") -> InlineKeyboardMarkup:
    def mark(label: str, key: str) -> str:
        return f"• {label}" if key == active else label

    return _markup([
        [
            InlineKeyboardButton(mark("Overview", "overview"), callback_data="help:overview"),
            InlineKeyboardButton(mark("Search", "search"), callback_data="help:search"),
        ],
        [
            InlineKeyboardButton(mark("Lens", "lens"), callback_data="help:lens"),
            InlineKeyboardButton(mark("Filters", "filters"), callback_data="help:filters"),
        ],
        [
            InlineKeyboardButton("🎛 Open Filters", callback_data="flt:menu"),
            InlineKeyboardButton("⚙️ Settings", callback_data="set:menu"),
        ],
    ])


def result_keyboard(
    session_id: str,
    index: int,
    total_on_page: int,
    page: int,
    has_next_page: bool,
    image: dict[str, Any],
    is_fav: bool = False,
    can_related: bool = True,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []

    # Primary navigation row
    nav_row: list[InlineKeyboardButton] = []
    if index > 0:
        nav_row.append(InlineKeyboardButton("◀️ Prev", callback_data=f"nav:{session_id}:{index - 1}"))
    elif page > 1:
        nav_row.append(InlineKeyboardButton(f"⏮ P{page - 1}", callback_data=f"pg:{session_id}:{page - 1}"))
    else:
        nav_row.append(InlineKeyboardButton("·", callback_data="noop"))

    nav_row.append(InlineKeyboardButton(f"{index + 1}/{total_on_page}", callback_data=f"list:{session_id}:{(index // 8) * 8}"))

    if index + 1 < total_on_page:
        nav_row.append(InlineKeyboardButton("Next ▶️", callback_data=f"nav:{session_id}:{index + 1}"))
    elif has_next_page:
        nav_row.append(InlineKeyboardButton(f"P{page + 1} ⏭", callback_data=f"pg:{session_id}:{page + 1}"))
    else:
        nav_row.append(InlineKeyboardButton("·", callback_data="noop"))
    rows.append(nav_row)

    # Action row
    action_row = [
        InlineKeyboardButton("🧾 Details", callback_data=f"det:{session_id}:{index}"),
    ]
    if can_related:
        action_row.append(InlineKeyboardButton("🔁 Similar", callback_data=f"rel:{session_id}:{index}"))
    action_row.append(
        InlineKeyboardButton("★ Saved" if is_fav else "☆ Save", callback_data=f"fav:t:{session_id}:{index}")
    )
    rows.append(action_row)

    # Batch / Lens / Tools row
    tools_row = [
        InlineKeyboardButton("🗂 Album ×5", callback_data=f"alb:{session_id}:{index}:5"),
        InlineKeyboardButton("📋 List", callback_data=f"list:{session_id}:{(index // 8) * 8}"),
        InlineKeyboardButton("🔬 Lens", callback_data=f"lens:{session_id}:{index}:exact"),
    ]
    rows.append(tools_row)

    # External URL row
    url_row: list[InlineKeyboardButton] = []
    if image.get("link"):
        url_row.append(InlineKeyboardButton("↗️ Original", url=image["link"]))
    page_link = (image.get("source") or {}).get("page_link")
    if page_link:
        url_row.append(InlineKeyboardButton("🌐 Source", url=page_link))
    if url_row:
        rows.append(url_row)

    # Quick page / filter jump
    bottom_row: list[InlineKeyboardButton] = [
        InlineKeyboardButton("🎛 Filters", callback_data="flt:menu"),
    ]
    if image.get("link"):
        bottom_row.append(InlineKeyboardButton("📎 File", callback_data=f"doc:{session_id}:{index}"))
    if has_next_page:
        bottom_row.append(InlineKeyboardButton(f"Next Page ({page + 1})", callback_data=f"pg:{session_id}:{page + 1}"))
    rows.append(bottom_row)

    return _markup(rows)


def list_keyboard(session_id: str, start_idx: int, total: int, page: int, has_next_page: bool) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    nav: list[InlineKeyboardButton] = []
    if start_idx > 0:
        nav.append(InlineKeyboardButton("◀️ Prev 8", callback_data=f"list:{session_id}:{max(0, start_idx - 8)}"))
    nav.append(InlineKeyboardButton("🖼 Card View", callback_data=f"nav:{session_id}:{start_idx}"))
    if start_idx + 8 < total:
        nav.append(InlineKeyboardButton("Next 8 ▶️", callback_data=f"list:{session_id}:{start_idx + 8}"))
    rows.append(nav)

    extra: list[InlineKeyboardButton] = [
        InlineKeyboardButton("🗂 Send Album ×5", callback_data=f"alb:{session_id}:{start_idx}:5"),
    ]
    if has_next_page:
        extra.append(InlineKeyboardButton(f"Page {page + 1} ⏭", callback_data=f"pg:{session_id}:{page + 1}"))
    rows.append(extra)
    return _markup(rows)


def filters_menu_keyboard(current: dict[str, Any]) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    keys = list(FILTER_LABELS.keys())
    for i in range(0, len(keys), 2):
        pair = []
        for key in keys[i : i + 2]:
            val = current.get(key) or ("moderate" if key == "safe" else "any")
            label = FILTER_LABELS[key]
            badge = f" [{val}]" if val not in ("any",) else ""
            pair.append(InlineKeyboardButton(f"{label}{badge}", callback_data=f"flt:cat:{key}"))
        rows.append(pair)

    rows.append([
        InlineKeyboardButton("🔄 Reset All", callback_data="flt:reset"),
        InlineKeyboardButton("⚙️ Settings", callback_data="set:menu"),
    ])
    return _markup(rows)


def filter_options_keyboard(category: str, current_value: str | None) -> InlineKeyboardMarkup:
    opts = FILTER_OPTIONS.get(category, [])
    rows: list[list[InlineKeyboardButton]] = []
    cols = 3 if len(opts) > 6 else 2
    for i in range(0, len(opts), cols):
        row = []
        for label, val in opts[i : i + cols]:
            active = (current_value or "any") == val
            prefix = "✅ " if active else ""
            row.append(InlineKeyboardButton(f"{prefix}{label}", callback_data=f"flt:set:{category}:{val}"))
        rows.append(row)
    rows.append([InlineKeyboardButton("⬅️ Back to Filters", callback_data="flt:menu")])
    return _markup(rows)


def settings_keyboard(prefs: dict[str, Any]) -> InlineKeyboardMarkup:
    spoilers = "ON" if prefs.get("show_spoilers", True) else "OFF"
    mode = prefs.get("default_mode", "card").upper()
    album_size = prefs.get("album_size", 5)
    country = prefs.get("country", "US")
    language = prefs.get("language", "en").upper()
    return _markup([
        [
            InlineKeyboardButton(f"🖼 Mode: {mode}", callback_data="set:tog:mode"),
            InlineKeyboardButton(f"🗂 Album: {album_size}", callback_data="set:tog:album"),
        ],
        [
            InlineKeyboardButton(f"✨ Spoilers: {spoilers}", callback_data="set:tog:spoilers"),
            InlineKeyboardButton(f"🌍 {country} / {language}", callback_data="set:tog:region"),
        ],
        [
            InlineKeyboardButton("🎛 Filters", callback_data="flt:menu"),
            InlineKeyboardButton("📚 Help", callback_data="help:overview"),
        ],
    ])


def suggestions_keyboard(suggestions: list[dict[str, Any]], token: str) -> InlineKeyboardMarkup:
    rows = []
    for idx, item in enumerate(suggestions[:10]):
        text = item.get("value") or item.get("suggestion") or (item if isinstance(item, str) else "")
        if not text:
            continue
        display = text if len(text) <= 42 else text[:41] + "…"
        rows.append([InlineKeyboardButton(f"🔎 {display}", callback_data=f"sug:{token}:{idx}")])
    return _markup(rows)


def history_keyboard(items: list[str]) -> InlineKeyboardMarkup:
    rows = []
    for idx, q in enumerate(items[:8]):
        display = q if len(q) <= 42 else q[:41] + "…"
        rows.append([InlineKeyboardButton(f"↩️ {display}", callback_data=f"hist:run:{idx}")])
    if items:
        rows.append([InlineKeyboardButton("🗑 Clear History", callback_data="hist:clear")])
    return _markup(rows)


def favorites_keyboard(items: list[dict[str, Any]], page: int = 0, per_page: int = 5) -> InlineKeyboardMarkup:
    start = page * per_page
    chunk = items[start : start + per_page]
    rows: list[list[InlineKeyboardButton]] = []
    for idx, img in enumerate(chunk, start=start):
        title = (img.get("title") or "Image").strip()
        short = title if len(title) <= 32 else title[:31] + "…"
        rows.append([
            InlineKeyboardButton(f"🖼 {short}", callback_data=f"fav:open:{idx}"),
            InlineKeyboardButton("✖", callback_data=f"fav:del:{idx}:{page}"),
        ])
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton("◀️ Prev", callback_data=f"fav:list:{page - 1}"))
    if start + per_page < len(items):
        nav.append(InlineKeyboardButton("Next ▶️", callback_data=f"fav:list:{page + 1}"))
    if nav:
        rows.append(nav)
    if items:
        rows.append([InlineKeyboardButton("🗑 Clear Favorites", callback_data="fav:clear")])
    return _markup(rows)


def details_keyboard(session_id: str | None, index: int | None, image: dict[str, Any]) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    if session_id is not None and index is not None:
        rows.append([
            InlineKeyboardButton("🔁 Similar Images", callback_data=f"rel:{session_id}:{index}"),
            InlineKeyboardButton("🔬 Reverse Search", callback_data=f"lens:{session_id}:{index}:exact"),
        ])
        rows.append([
            InlineKeyboardButton("⬅️ Back to Result", callback_data=f"nav:{session_id}:{index}"),
        ])
    url_row = []
    if image.get("link"):
        url_row.append(InlineKeyboardButton("↗️ Original", url=image["link"]))
    src = (image.get("source") or {}).get("page_link")
    if src:
        url_row.append(InlineKeyboardButton("🌐 Source", url=src))
    if url_row:
        rows.append(url_row)
    return _markup(rows)


def reverse_keyboard(token: str, match_type: str) -> InlineKeyboardMarkup:
    exact_label = "✅ Exact Pages" if match_type == "exact" else "Exact Pages"
    visual_label = "✅ Visual Matches" if match_type == "visual" else "Visual Matches"
    return _markup([
        [
            InlineKeyboardButton(exact_label, callback_data=f"rev:{token}:exact"),
            InlineKeyboardButton(visual_label, callback_data=f"rev:{token}:visual"),
        ],
    ])
