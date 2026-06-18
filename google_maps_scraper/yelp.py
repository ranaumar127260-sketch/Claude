"""Yelp business-listing scraper.

Searches Yelp for a term + location and parses the business cards on the
results pages. Yelp's markup changes often and its Terms of Service restrict
automated access — use this for personal/educational purposes, keep request
volume low, and prefer the official Yelp Fusion API for anything production.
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

BASE = "https://www.yelp.com"
SEARCH_URL = BASE + "/search?find_desc={term}&find_loc={location}"


class YelpScraper(BrowserScraper):
    """Scrape business listings from Yelp search results."""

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
            page_index = 0
            while collected < max_results:
                url = SEARCH_URL.format(
                    term=quote_plus(term), location=quote_plus(location)
                )
                if page_index:
                    url += f"&start={page_index * 10}"
                if not self._goto(page, url):
                    return
                try:
                    page.wait_for_selector("[data-testid='serp-ia-card'], "
                                           "div[class*='searchResult']", timeout=self.timeout)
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
                page_index += 1
        finally:
            page.close()

    def _result_cards(self, page: Page):
        loc = page.locator("[data-testid='serp-ia-card'], div[class*='searchResult']")
        return [loc.nth(i) for i in range(loc.count())]

    def _parse_card(self, card) -> Place | None:
        try:
            place = Place()
            name_link = card.locator("a[href*='/biz/']").first
            if not name_link.count():
                return None
            place.name = (name_link.inner_text() or "").strip()
            href = name_link.get_attribute("href") or ""
            place.url = urljoin(BASE, href) if href else ""

            place.rating = parse_float(
                self._first_attr(card, "[role='img'][aria-label*='star']", "aria-label")
            )
            place.reviews = parse_review_count(
                self._first_text(card, "[class*='reviewCount'], span[class*='review']")
            )
            place.category = self._first_text(
                card, "[class*='priceCategory'] span, span[class*='category']"
            )
            place.address = self._first_text(card, "address, [class*='address']")
            place.phone = self._first_text(card, "[class*='phone']")
            return place
        except Exception as exc:  # one bad card shouldn't abort the run
            logger.warning("Failed to parse Yelp card: %s", exc)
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
