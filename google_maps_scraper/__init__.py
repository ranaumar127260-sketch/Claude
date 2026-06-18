"""A Python web scraper toolkit for public business listings.

Sources: Google Maps, Yelp and Yellow Pages, plus a contact extractor that
harvests public emails/phone numbers from business websites.
"""

from typing import TYPE_CHECKING

from .extractors import extract_contacts, extract_emails, extract_phones
from .models import Place

if TYPE_CHECKING:  # pragma: no cover
    from .contacts import ContactScraper
    from .scraper import GoogleMapsScraper
    from .yelp import YelpScraper
    from .yellowpages import YellowPagesScraper

__all__ = [
    "Place",
    "GoogleMapsScraper",
    "YelpScraper",
    "YellowPagesScraper",
    "ContactScraper",
    "extract_emails",
    "extract_phones",
    "extract_contacts",
]
__version__ = "0.2.0"

# Lazily import the Playwright-backed scrapers so the lightweight model and
# pure extractors stay usable without Playwright installed.
_LAZY = {
    "GoogleMapsScraper": ("scraper", "GoogleMapsScraper"),
    "YelpScraper": ("yelp", "YelpScraper"),
    "YellowPagesScraper": ("yellowpages", "YellowPagesScraper"),
    "ContactScraper": ("contacts", "ContactScraper"),
}


def __getattr__(name: str):
    if name in _LAZY:
        import importlib

        module_name, attr = _LAZY[name]
        module = importlib.import_module(f".{module_name}", __name__)
        return getattr(module, attr)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
