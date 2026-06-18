"""Tests for the Place model and CSV/JSON exporters (no Playwright required)."""

import csv
import json

from google_maps_scraper.export import to_csv, to_json
from google_maps_scraper.models import Place


def sample_place():
    return Place(
        name="Blue Bottle Coffee",
        category="Coffee shop",
        address="1 Main St, NY",
        phone="+1 212-555-1234",
        website="https://bluebottle.com",
        rating=4.5,
        reviews=1234,
        plus_code="87G7",
        latitude=40.7128,
        longitude=-74.0060,
        url="https://maps.google.com/?cid=1",
    )


class TestPlace:
    def test_to_dict_includes_all_fields(self):
        d = sample_place().to_dict()
        assert d["name"] == "Blue Bottle Coffee"
        assert d["rating"] == 4.5
        assert d["extra"] == {}

    def test_defaults(self):
        p = Place()
        assert p.name == ""
        assert p.rating is None
        assert p.extra == {}

    def test_csv_fieldnames_excludes_extra(self):
        names = Place.csv_fieldnames()
        assert "extra" not in names
        assert "name" in names and "longitude" in names


class TestExport:
    def test_to_json_roundtrip(self, tmp_path):
        path = tmp_path / "out.json"
        to_json([sample_place()], str(path))
        data = json.loads(path.read_text(encoding="utf-8"))
        assert len(data) == 1
        assert data[0]["name"] == "Blue Bottle Coffee"
        assert data[0]["reviews"] == 1234

    def test_to_csv_writes_header_and_row(self, tmp_path):
        path = tmp_path / "out.csv"
        to_csv([sample_place()], str(path))
        rows = list(csv.DictReader(path.open(encoding="utf-8")))
        assert len(rows) == 1
        assert rows[0]["name"] == "Blue Bottle Coffee"
        assert "extra" not in rows[0]

    def test_to_csv_empty(self, tmp_path):
        path = tmp_path / "empty.csv"
        to_csv([], str(path))
        # Header row should still be present.
        assert path.read_text(encoding="utf-8").startswith("name,")
