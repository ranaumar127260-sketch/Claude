"""Data models for scraped Google Maps results."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from typing import Any


@dataclass
class Place:
    """A single business/place listing scraped from Google Maps."""

    name: str = ""
    category: str = ""
    address: str = ""
    phone: str = ""
    email: str = ""
    website: str = ""
    rating: float | None = None
    reviews: int | None = None
    plus_code: str = ""
    latitude: float | None = None
    longitude: float | None = None
    url: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Return a flat, JSON-serializable dict of this place."""
        return asdict(self)

    @classmethod
    def csv_fieldnames(cls) -> list[str]:
        """Column names used when exporting to CSV (excludes nested `extra`)."""
        return [f.name for f in fields(cls) if f.name != "extra"]
