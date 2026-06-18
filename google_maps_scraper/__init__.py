"""A Python web scraper for Google Maps place listings."""

from typing import TYPE_CHECKING

from .models import Place

if TYPE_CHECKING:  # pragma: no cover
    from .scraper import GoogleMapsScraper

__all__ = ["Place", "GoogleMapsScraper"]
__version__ = "0.1.0"


def __getattr__(name: str):
    # Import the Playwright-backed scraper lazily so that the lightweight
    # `Place` model and exporters remain usable without Playwright installed.
    if name == "GoogleMapsScraper":
        from .scraper import GoogleMapsScraper

        return GoogleMapsScraper
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
