"""Per-call stage reporting from the (threaded) scraper to whoever is waiting."""
from contextvars import ContextVar

reporter: ContextVar = ContextVar("progress_reporter", default=None)


def report(stage: str) -> None:
    callback = reporter.get()
    if callback:
        callback(stage)
