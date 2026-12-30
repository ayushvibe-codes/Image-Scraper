"""One status message, edited in place as real search stages happen."""
from __future__ import annotations

import asyncio
import time

from bot.ui import formatting as fmt

STAGES = {
    "queued": (1, "waiting for a free slot"),
    "connect": (2, "preparing browser session"),
    "fetch": (3, "fetching google results"),
    "more": (4, "loading more images"),
    "process": (5, "processing images"),
}
TICK = 3.0  # seconds between edits; keeps well inside Telegram's limits


def render(query: str, stage: str, elapsed: int) -> str:
    step, label = STAGES.get(stage, STAGES["queued"])
    bar = "▰" * step + "▱" * (len(STAGES) - step)
    spin = "◐◓◑◒"[int(elapsed / TICK) % 4]
    slow = "\n<i>Still working. A first search can take a few minutes.</i>" if elapsed > 30 else ""
    return (
        f"🔎 <b>{fmt.sc('searching')}</b>  {fmt.esc(fmt.truncate(query, 50))}\n"
        f"<code>{bar}</code>  {step}/{len(STAGES)}\n"
        f"{spin} {fmt.sc(label)} · {elapsed}s{slow}"
    )


async def run_with_progress(status, query: str, start):
    """``start(on_stage)`` returns the search coroutine."""
    stage = "queued"

    def on_stage(value: str) -> None:
        nonlocal stage
        stage = value

    began = time.monotonic()
    task = asyncio.create_task(start(on_stage))
    try:
        while True:
            done, _ = await asyncio.wait({task}, timeout=TICK)
            if done:
                return task.result()
            try:
                await status.edit_text(render(query, stage, int(time.monotonic() - began)), parse_mode="HTML")
            except Exception:
                pass  # a failed progress edit must never fail the search
    finally:
        if not task.done():
            task.cancel()
