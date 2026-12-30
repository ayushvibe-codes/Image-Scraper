"""Minimal marshmallow field definitions used by google_images and google_lens.

Replaces the original google_search/schemas.py which also imported unrelated
news/finance/patents/trends modules.
"""
from __future__ import annotations

from google_search import refs
from schema_fields import CountryCodeField, LanguageCodeField, RefField


def CountryField(**kwargs):
    kwargs.setdefault("load_default", "US")
    kwargs.setdefault("metadata", {"description": "Google country (gl), ISO-2; default US"})
    return CountryCodeField(**kwargs)


def LanguageField(**kwargs):
    kwargs.setdefault("load_default", "en")
    kwargs.setdefault("metadata", {"description": "Interface language (hl), ISO 639-1; default en"})
    return LanguageCodeField(**kwargs)


class LocationField(RefField):
    resolver = staticmethod(refs.resolve_location)
    required = False

    def __init__(self, **kwargs):
        kwargs.setdefault("required", False)
        kwargs.setdefault("load_default", None)
        super().__init__(**kwargs)
