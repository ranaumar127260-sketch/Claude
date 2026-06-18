"""Tests for the pure email/phone extractors (no Playwright required)."""

from google_maps_scraper.extractors import (
    extract_contacts,
    extract_emails,
    extract_phones,
)


class TestExtractEmails:
    def test_basic(self):
        assert extract_emails("Reach us at hello@example.org") == ["hello@example.org"]

    def test_dedup_and_lowercase(self):
        text = "A: Sales@Foo.com B: sales@foo.com"
        assert extract_emails(text) == ["sales@foo.com"]

    def test_multiple(self):
        text = "a@foo.com and b@bar.io"
        assert extract_emails(text) == ["a@foo.com", "b@bar.io"]

    def test_deobfuscates_at_and_dot(self):
        text = "info [at] acme [dot] co [dot] uk"
        assert extract_emails(text) == ["info@acme.co.uk"]

    def test_ignores_image_sprites(self):
        assert extract_emails("logo@2x.png referenced here") == []

    def test_ignores_blocklisted_domains(self):
        assert extract_emails("noreply@example.com") == []

    def test_none_and_empty(self):
        assert extract_emails(None) == []
        assert extract_emails("") == []


class TestExtractPhones:
    def test_us_format(self):
        assert "(415) 555-2671" in extract_phones("Call (415) 555-2671 today")

    def test_international(self):
        phones = extract_phones("Berlin office: +49 30 1234567")
        assert any("49" in p for p in phones)

    def test_dedup_on_digits(self):
        text = "(030) 1234567 or 030 1234567"
        # Same digit sequence -> a single entry.
        assert len(extract_phones(text)) == 1

    def test_rejects_too_short(self):
        assert extract_phones("only 12345 here") == []

    def test_rejects_too_long(self):
        assert extract_phones("1234567890123456789") == []

    def test_none_and_empty(self):
        assert extract_phones(None) == []
        assert extract_phones("") == []


class TestExtractContacts:
    def test_returns_both(self):
        result = extract_contacts("Email a@b.com or call (212) 555-1212")
        assert result["emails"] == ["a@b.com"]
        assert len(result["phones"]) == 1
