"""Pure parsing helpers for Google Maps data.

These functions operate on plain strings (URLs, aria-labels, text snippets) and
have no dependency on Playwright, which keeps them trivially unit-testable.
"""

from __future__ import annotations

import re

# Pull lat/lng out of a Google Maps place URL, e.g.
# https://www.google.com/maps/place/.../@40.7,-73.9,17z/...
_LATLNG_RE = re.compile(r"@(-?\d+\.\d+),(-?\d+\.\d+)")
_DIGITS_RE = re.compile(r"([\d,.]+)")


def parse_latlng(url: str | None) -> tuple[float | None, float | None]:
    """Extract (latitude, longitude) from a Maps URL, or (None, None)."""
    if not url:
        return None, None
    match = _LATLNG_RE.search(url)
    if match:
        return float(match.group(1)), float(match.group(2))
    return None, None


def parse_review_count(label: str | None) -> int | None:
    """Extract an integer review count from a label like '1,234 reviews'."""
    if not label:
        return None
    match = _DIGITS_RE.search(label)
    if not match:
        return None
    digits = match.group(1).replace(",", "").replace(".", "")
    try:
        return int(digits)
    except ValueError:
        return None


def parse_float(value: str | None) -> float | None:
    """Parse a rating-like float, tolerating comma decimal separators."""
    if not value:
        return None
    cleaned = value.strip()
    # Locale-formatted ratings may use a comma decimal separator ("4,5").
    if "," in cleaned and "." not in cleaned:
        cleaned = cleaned.replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return None


def strip_label_prefix(text: str | None, label: str) -> str:
    """Strip a leading 'Label:' prefix from an aria-label string.

    Google's aria-labels look like ``"Address: 123 Main St"``; this returns
    just the value portion.
    """
    if not text:
        return ""
    return re.sub(rf"(?i)^{re.escape(label)}:\s*", "", text).strip()
