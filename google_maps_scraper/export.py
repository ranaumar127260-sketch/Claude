"""Helpers for writing scraped places to CSV or JSON."""

from __future__ import annotations

import csv
import json
from typing import Iterable

from .models import Place


def to_json(places: Iterable[Place], path: str, indent: int = 2) -> None:
    """Write places to a JSON file."""
    data = [p.to_dict() for p in places]
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=indent)


def to_csv(places: Iterable[Place], path: str) -> None:
    """Write places to a CSV file (the nested `extra` field is omitted)."""
    fieldnames = Place.csv_fieldnames()
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for place in places:
            row = place.to_dict()
            row.pop("extra", None)
            writer.writerow(row)
