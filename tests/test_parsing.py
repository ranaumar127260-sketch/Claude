"""Tests for the pure parsing helpers (no Playwright required)."""

from google_maps_scraper.parsing import (
    parse_float,
    parse_latlng,
    parse_review_count,
    strip_label_prefix,
)


class TestParseLatLng:
    def test_extracts_coordinates(self):
        url = "https://www.google.com/maps/place/Cafe/@40.7128,-74.0060,17z/data=x"
        assert parse_latlng(url) == (40.7128, -74.0060)

    def test_handles_positive_and_negative(self):
        assert parse_latlng("@-33.8688,151.2093,15z") == (-33.8688, 151.2093)

    def test_missing_coordinates(self):
        assert parse_latlng("https://www.google.com/maps/place/Cafe") == (None, None)

    def test_none_and_empty(self):
        assert parse_latlng(None) == (None, None)
        assert parse_latlng("") == (None, None)


class TestParseReviewCount:
    def test_plain_number(self):
        assert parse_review_count("42 reviews") == 42

    def test_thousands_separator(self):
        assert parse_review_count("1,234 reviews") == 1234

    def test_european_separator(self):
        assert parse_review_count("1.234 Rezensionen") == 1234

    def test_no_digits(self):
        assert parse_review_count("No reviews yet") is None

    def test_none(self):
        assert parse_review_count(None) is None


class TestParseFloat:
    def test_dot_decimal(self):
        assert parse_float("4.5") == 4.5

    def test_comma_decimal(self):
        assert parse_float("4,5") == 4.5

    def test_whitespace(self):
        assert parse_float("  3.9 ") == 3.9

    def test_invalid(self):
        assert parse_float("n/a") is None

    def test_none_and_empty(self):
        assert parse_float(None) is None
        assert parse_float("") is None


class TestStripLabelPrefix:
    def test_strips_prefix_case_insensitive(self):
        assert strip_label_prefix("Address: 1 Main St", "address") == "1 Main St"

    def test_strips_phone(self):
        assert strip_label_prefix("Phone: +1 212-555-1234", "phone") == "+1 212-555-1234"

    def test_no_prefix_returns_text(self):
        assert strip_label_prefix("1 Main St", "address") == "1 Main St"

    def test_none(self):
        assert strip_label_prefix(None, "address") == ""
