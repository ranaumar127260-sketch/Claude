"""Tests for the scraper's logic using fake pages (no real browser)."""

import pytest

pytest.importorskip("playwright")

from playwright.sync_api import Error as PlaywrightError  # noqa: E402

from google_maps_scraper.scraper import GoogleMapsScraper  # noqa: E402
from tests.conftest import FakeElement, FakePage  # noqa: E402

FEED = "div[role='feed']"
ANCHORS = "div[role='feed'] a[href*='/maps/place/']"


def make_scraper(**kwargs):
    # Constructed without entering the context manager; we only call internals.
    return GoogleMapsScraper(scroll_pause=0, retry_backoff=0, **kwargs)


class TestGoto:
    def test_succeeds_first_try(self):
        scraper = make_scraper()
        page = FakePage()
        assert scraper._goto(page, "http://x") is True
        assert page.goto_calls == ["http://x"]

    def test_retries_then_succeeds(self, monkeypatch):
        sleeps = []
        monkeypatch.setattr("time.sleep", lambda s: sleeps.append(s))
        scraper = make_scraper(max_retries=3)
        page = FakePage(goto_errors=2, error=PlaywrightError("boom"))
        assert scraper._goto(page, "http://x") is True
        assert len(page.goto_calls) == 3
        assert len(sleeps) == 2  # slept before each of the 2 retries

    def test_gives_up_after_max_retries(self, monkeypatch):
        monkeypatch.setattr("time.sleep", lambda s: None)
        scraper = make_scraper(max_retries=2)
        page = FakePage(goto_errors=5, error=PlaywrightError("boom"))
        assert scraper._goto(page, "http://x") is False
        assert len(page.goto_calls) == 2


class TestCollectResultLinks:
    def test_collects_unique_links_and_stops_at_end(self):
        scraper = make_scraper()
        anchors = [
            FakeElement(attrs={"href": "https://maps.google.com/maps/place/A"}),
            FakeElement(attrs={"href": "https://maps.google.com/maps/place/B"}),
            # Duplicate of A should be de-duplicated.
            FakeElement(attrs={"href": "https://maps.google.com/maps/place/A"}),
        ]
        page = FakePage(
            selectors={FEED: [FakeElement()], ANCHORS: anchors},
            texts={"You've reached the end of the list": 1},
        )
        links = scraper._collect_result_links(page, max_results=50)
        assert links == [
            "https://maps.google.com/maps/place/A",
            "https://maps.google.com/maps/place/B",
        ]

    def test_respects_max_results(self):
        scraper = make_scraper()
        anchors = [
            FakeElement(attrs={"href": f"https://maps.google.com/maps/place/{i}"})
            for i in range(10)
        ]
        page = FakePage(selectors={FEED: [FakeElement()], ANCHORS: anchors})
        links = scraper._collect_result_links(page, max_results=3)
        assert len(links) == 3

    def test_no_feed_returns_empty(self):
        scraper = make_scraper()
        page = FakePage(url="https://www.google.com/maps/search/x")
        assert scraper._collect_result_links(page, max_results=10) == []

    def test_single_match_redirects_to_place(self):
        scraper = make_scraper()
        page = FakePage(url="https://www.google.com/maps/place/OnlyOne/@1.0,2.0,17z")
        assert scraper._collect_result_links(page, max_results=10) == [page.url]


class TestScrapePlace:
    def _page(self):
        url = "https://www.google.com/maps/place/Blue+Bottle/@40.7128,-74.0060,17z/x"
        return FakePage(
            url=url,
            selectors={
                "h1": [FakeElement(text="Blue Bottle Coffee")],
                "div.F7nice span[aria-hidden='true']": [FakeElement(text="4.5")],
                "div.F7nice span[aria-label*='review']": [
                    FakeElement(attrs={"aria-label": "1,234 reviews"})
                ],
                "button[jsaction*='category']": [FakeElement(text="Coffee shop")],
                "button[data-item-id='address']": [
                    FakeElement(attrs={"aria-label": "Address: 1 Main St, NY"})
                ],
                "a[data-item-id='authority']": [
                    FakeElement(attrs={"href": "https://bluebottle.com"})
                ],
                "button[data-item-id^='phone']": [
                    FakeElement(attrs={"aria-label": "Phone: +1 212-555-1234"})
                ],
                "button[data-item-id='oloc']": [
                    FakeElement(attrs={"aria-label": "Plus code: 87G7"})
                ],
            },
        )

    def test_parses_full_place(self):
        scraper = make_scraper()
        page = self._page()
        place = scraper._scrape_place(page, page.url)
        assert place is not None
        assert place.name == "Blue Bottle Coffee"
        assert place.category == "Coffee shop"
        assert place.rating == 4.5
        assert place.reviews == 1234
        assert place.address == "1 Main St, NY"
        assert place.website == "https://bluebottle.com"
        assert place.phone == "+1 212-555-1234"
        assert place.plus_code == "87G7"
        assert place.latitude == 40.7128
        assert place.longitude == -74.0060

    def test_missing_h1_returns_none(self):
        scraper = make_scraper()
        page = FakePage(url="http://x", selectors={})  # no h1 registered
        assert scraper._scrape_place(page, "http://x") is None

    def test_navigation_failure_returns_none(self, monkeypatch):
        monkeypatch.setattr("time.sleep", lambda s: None)
        scraper = make_scraper(max_retries=1)
        page = FakePage(goto_errors=5, error=PlaywrightError("boom"))
        assert scraper._scrape_place(page, "http://x") is None


class TestIterSearchGuard:
    def test_raises_without_context(self):
        scraper = make_scraper()
        with pytest.raises(RuntimeError, match="context manager"):
            list(scraper.iter_search("coffee"))
