"""Yellow Pages (yellowpages.com) business-listing scraper.

Searches Yellow Pages for a term + location and parses the result cards, which
conveniently expose name, phone, address, categories and website right on the
listing. As with any directory, respect the site's Terms of Service, keep
request volume modest, and use the data responsibly.
"""

from __future__ import annotations

import logging
from typing import Iterator
from urllib.parse import quote_plus, urljoin

from playwright.sync_api import Page, TimeoutError as PlaywrightTimeoutError

from .base import BrowserScraper
from .models import Place
from .parsing import parse_float, parse_review_count

logger = logging.getLogger(__name__)

BASE = "https://www.yellowpages.com"
SEARCH_URL = BASE + "/search?search_terms={term}&geo_location_terms={location}"


class YellowPagesScraper(BrowserScraper):
    """Scrape business listings from Yellow Pages search results."""

    def search(
        self, term: str, location: str = "", max_results: int = 30
    ) -> list[Place]:
        return list(self.iter_search(term, location, max_results=max_results))

    def iter_search(
        self, term: str, location: str = "", max_results: int = 30
    ) -> Iterator[Place]:
        page = self._new_page()
        try:
            collected = 0
            page_num = 1
            while collected < max_results:
                url = SEARCH_URL.format(
                    term=quote_plus(term), location=quote_plus(location)
                )
                if page_num > 1:
                    url += f"&page={page_num}"
                if not self._goto(page, url):
                    return
                try:
                    page.wait_for_selector("div.result, .search-results .result",
                                           timeout=self.timeout)
                except PlaywrightTimeoutError:
                    return

                cards = self._result_cards(page)
                if not cards:
                    return
                for card in cards:
                    if collected >= max_results:
                        return
                    place = self._parse_card(card)
                    if place is not None and place.name:
                        collected += 1
                        yield place
                page_num += 1
        finally:
            page.close()

    def _result_cards(self, page: Page):
        loc = page.locator("div.result, .search-results .result")
        return [loc.nth(i) for i in range(loc.count())]

    def _parse_card(self, card) -> Place | None:
        try:
            place = Place()
            place.name = self._first_text(card, "a.business-name")
            href = self._first_attr(card, "a.business-name", "href")
            place.url = urljoin(BASE, href) if href else ""
            place.phone = self._first_text(card, "div.phones, .phone")
            place.address = self._first_text(card, "div.street-address, .adr")
            locality = self._first_text(card, "div.locality")
            if locality:
                place.address = (place.address + " " + locality).strip()
            place.category = self._first_text(card, "div.categories, .categories")
            place.website = self._first_attr(card, "a.track-visit-website", "href")
            place.rating = parse_float(
                self._first_attr(card, "[class*='rating'] [class*='count']", "aria-label")
                or self._first_attr(card, ".result-rating", "class")
            )
            place.reviews = parse_review_count(self._first_text(card, "span.count"))
            return place
        except Exception as exc:
            logger.warning("Failed to parse Yellow Pages card: %s", exc)
            return None

    @staticmethod
    def _first_text(card, selector: str) -> str:
        try:
            loc = card.locator(selector).first
            if loc.count():
                return (loc.inner_text() or "").strip()
        except Exception:
            pass
        return ""

    @staticmethod
    def _first_attr(card, selector: str, attr: str) -> str:
        try:
            loc = card.locator(selector).first
            if loc.count():
                return (loc.get_attribute(attr) or "").strip()
        except Exception:
            pass
        return ""
