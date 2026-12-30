"""Rich messages (Bot API 10.3): buttons live inside the message bubble.

``RichBot`` upgrades every HTML message that carries an inline keyboard, so
handlers keep using ``reply_text`` / ``edit_text`` as before. If Telegram
refuses a rich payload, the classic message + keyboard is sent instead.
"""
from __future__ import annotations

import logging
import os
import warnings
from html.parser import HTMLParser
from typing import Any

from telegram import InlineKeyboardMarkup, Message
from telegram.error import BadRequest, EndPointNotFound
from telegram.ext import ExtBot
from telegram.warnings import PTBUserWarning

logger = logging.getLogger(__name__)
# rich fields are newer than the library's typed methods, so raw requests are intentional
warnings.filterwarnings("ignore", message="Please use 'Bot.", category=PTBUserWarning)

ENABLED = os.environ.get("RICH_MESSAGES", "true").strip().lower() not in {"0", "false", "no", "off"}

_STYLES = {"b": "bold", "strong": "bold", "i": "italic", "em": "italic", "u": "underline",
           "s": "strikethrough", "code": "code", "tg-spoiler": "spoiler", "a": "url"}


class _Blocks(HTMLParser):
    """Convert the Telegram HTML subset used by this bot into rich blocks."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[dict] = []
        self.quote: tuple[bool, list[dict]] | None = None  # (expandable, blocks)
        self.stack: list[tuple[str, dict, list]] = []
        self.line: list[Any] = []

    def _target(self) -> list:
        return self.stack[-1][2] if self.stack else self.line

    def _flush(self) -> None:
        # one paragraph per line; styles still open are closed and reopened
        open_styles = [(tag, attrs) for tag, attrs, _ in self.stack]
        while self.stack:
            self._close()
        if self.line:
            out = self.quote[1] if self.quote else self.blocks
            out.append({"type": "paragraph", "text": self.line})
        self.line = []
        self.stack = [(tag, attrs, []) for tag, attrs in open_styles]

    def _close(self) -> None:
        tag, attrs, children = self.stack.pop()
        if not children:
            return
        node = {"type": _STYLES[tag], "text": children}
        if tag == "a":
            node["url"] = attrs.get("href", "")
        self._target().append(node)

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag == "blockquote":
            self._flush()
            self.quote = ("expandable" in dict(attrs), [])
        elif tag in _STYLES:
            self.stack.append((tag, dict(attrs), []))

    def handle_endtag(self, tag: str) -> None:
        if tag == "blockquote" and self.quote:
            self._flush()
            expandable, inner = self.quote
            self.quote = None
            if not inner:
                return
            if expandable:
                self.blocks.append({"type": "details", "summary": "Show more", "blocks": inner})
            else:
                self.blocks.append({"type": "blockquote", "blocks": inner})
        elif tag in _STYLES and self.stack and self.stack[-1][0] == tag:
            self._close()

    def handle_data(self, data: str) -> None:
        for i, part in enumerate(data.split("\n")):
            if i:
                self._flush()
            if part:
                self._target().append(part)


def html_to_blocks(text: str) -> list[dict]:
    parser = _Blocks()
    parser.feed(text)
    parser.close()
    parser._flush()
    return parser.blocks


def button_blocks(markup: InlineKeyboardMarkup | None) -> list[dict]:
    blocks = []
    for row in (markup.inline_keyboard if markup else []):
        buttons = []
        for button in row:
            data = button.to_dict()
            if data.get("callback_data") == "noop":
                data = {"text": data["text"], "disabled": {}}
            buttons.append(data)
        for i in range(0, len(buttons), 8):
            blocks.append({"type": "buttons", "buttons": buttons[i:i + 8], "align": "center"})
    return blocks


def rich_payload(text: str, markup: InlineKeyboardMarkup | None, photo_url: str | None = None) -> dict:
    blocks = html_to_blocks(text)
    if photo_url:
        blocks.insert(0, {"type": "photo", "photo": {"type": "photo", "media": photo_url}})
    return {"blocks": blocks + button_blocks(markup), "skip_entity_detection": True}


class RichBot(ExtBot):
    async def send_rich(self, chat_id, payload: dict, **extra) -> Message:
        kwargs = {"chat_id": chat_id, "rich_message": payload}
        kwargs.update({k: v for k, v in extra.items() if v is not None})
        return await self.do_api_request("sendRichMessage", api_kwargs=kwargs, return_type=Message)

    async def edit_rich(self, chat_id, message_id, payload: dict):
        return await self.do_api_request(
            "editMessageText",
            api_kwargs={"chat_id": chat_id, "message_id": message_id, "rich_message": payload},
            return_type=Message,
        )

    async def send_message(self, chat_id, text, parse_mode=None, *args, **kwargs):
        markup = kwargs.get("reply_markup")
        if ENABLED and not args and isinstance(markup, InlineKeyboardMarkup):
            try:
                return await self.send_rich(
                    chat_id,
                    rich_payload(text, markup),
                    message_thread_id=kwargs.get("message_thread_id"),
                    reply_parameters=kwargs.get("reply_parameters"),
                )
            except (BadRequest, EndPointNotFound) as exc:
                logger.warning("Rich send refused, using classic message: %s", exc)
        return await super().send_message(chat_id, text, parse_mode, *args, **kwargs)

    async def edit_message_text(self, text, chat_id=None, message_id=None, *args, **kwargs):
        markup = kwargs.get("reply_markup")
        if ENABLED and chat_id and message_id and isinstance(markup, InlineKeyboardMarkup):
            try:
                return await self.edit_rich(chat_id, message_id, rich_payload(text, markup))
            except (BadRequest, EndPointNotFound) as exc:
                if "not modified" in str(exc).lower():
                    raise BadRequest("Message is not modified") from exc
                logger.warning("Rich edit refused, using classic message: %s", exc)
        return await super().edit_message_text(text, chat_id, message_id, *args, **kwargs)
