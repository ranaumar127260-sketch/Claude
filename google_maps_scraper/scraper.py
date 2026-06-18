"""Google Maps scraper built on Playwright.

Google Maps renders its results client-side, so a real browser engine is the
most reliable way to scrape it. This module drives a headless Chromium
instance, scrolls the results feed to load listings, opens each one and parses
the detail panel.
"""

from __future__ import annotations

import logging
import time
from typing import Iterator
from urllib.parse import quote_plus

from playwright.sync_api import (
    Error as PlaywrightError,
    Page,
    TimeoutError as PlaywrightTimeoutError,
    sync_playwright,
)

from .models import Place
from .parsing import parse_float, parse_latlng, parse_review_count, strip_label_prefix

SEARCH_URL = "https://www.google.com/maps/search/{query}/?hl=en"

logger = logging.getLogger(__name__)


class GoogleMapsScraper:
    """Scrape place listings from a Google Maps text search.

    Example:
        >>> with GoogleMapsScraper(headless=True) as scraper:
        ...     places = scraper.search("coffee shops in Berlin", max_results=20)
    """

    def __init__(
        self,
        headless: bool = True,
        timeout: float = 30.0,
        scroll_pause: float = 1.5,
        locale: str = "en-US",
        ignore_https_errors: bool = False,
        max_retries: int = 3,
        retry_backoff: float = 2.0,
    ) -> None:
        self.headless = headless
        self.timeout = timeout * 1000  # Playwright uses milliseconds
        self.scroll_pause = scroll_pause
        self.locale = locale
        self.ignore_https_errors = ignore_https_errors
        self.max_retries = max(1, max_retries)
        self.retry_backoff = retry_backoff
        self._pw = None
        self._browser = None
        self._context = None

    # -- context manager plumbing -------------------------------------------
    def __enter__(self) -> "GoogleMapsScraper":
        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch(headless=self.headless)
        self._context = self._browser.new_context(
            locale=self.locale,
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 900},
            ignore_https_errors=self.ignore_https_errors,
        )
        self._context.set_default_timeout(self.timeout)
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def close(self) -> None:
        for obj in (self._context, self._browser):
            try:
                if obj is not None:
                    obj.close()
            except Exception:
                pass
        if self._pw is not None:
            try:
                self._pw.stop()
            except Exception:
                pass
        self._context = self._browser = self._pw = None

    # -- public API ----------------------------------------------------------
    def search(self, query: str, max_results: int = 50) -> list[Place]:
        """Search Google Maps for `query` and return up to `max_results` places."""
        return list(self.iter_search(query, max_results=max_results))

    def iter_search(self, query: str, max_results: int = 50) -> Iterator[Place]:
        """Like :meth:`search` but yields places as they are scraped."""
        if self._context is None:
            raise RuntimeError(
                "Scraper not started. Use it as a context manager: "
                "`with GoogleMapsScraper() as s: ...`"
            )

        page = self._context.new_page()
        try:
            if not self._goto(page, SEARCH_URL.format(query=quote_plus(query))):
                logger.error("Failed to load search page for %r", query)
                return
            self._dismiss_consent(page)

            links = self._collect_result_links(page, max_results)
            for url in links[:max_results]:
                place = self._scrape_place(page, url)
                if place is not None:
                    yield place
        finally:
            page.close()

    # -- internals -----------------------------------------------------------
    def _goto(self, page: Page, url: str) -> bool:
        """Navigate to `url`, retrying with exponential backoff on failure.

        Returns True if navigation succeeded within `max_retries` attempts.
        """
        for attempt in range(self.max_retries):
            try:
                page.goto(url, wait_until="domcontentloaded")
                return True
            except (PlaywrightTimeoutError, PlaywrightError) as exc:
                is_last = attempt == self.max_retries - 1
                logger.warning(
                    "Navigation to %s failed (attempt %d/%d): %s",
                    url,
                    attempt + 1,
                    self.max_retries,
                    exc,
                )
                if is_last:
                    return False
                # Exponential backoff: 1, backoff, backoff**2, ... seconds.
                time.sleep(self.retry_backoff ** attempt)
        return False

    def _dismiss_consent(self, page: Page) -> None:
        """Click through the EU cookie/consent interstitial if it appears."""
        selectors = [
            "button[aria-label*='Accept all']",
            "button[aria-label*='Reject all']",
            "form[action*='consent'] button",
        ]
        for selector in selectors:
            try:
                button = page.locator(selector).first
                if button.is_visible(timeout=2000):
                    button.click()
                    page.wait_for_timeout(1000)
                    return
            except PlaywrightTimeoutError:
                continue
            except Exception:
                continue

    def _collect_result_links(self, page: Page, max_results: int) -> list[str]:
        """Scroll the results feed and gather unique place URLs."""
        feed_selector = "div[role='feed']"
        try:
            page.wait_for_selector(feed_selector, timeout=self.timeout)
        except PlaywrightTimeoutError:
            # A single, exact match navigates straight to a place page.
            if "/maps/place/" in page.url:
                return [page.url]
            return []

        seen: list[str] = []
        seen_set: set[str] = set()
        stagnant_rounds = 0

        while len(seen) < max_results and stagnant_rounds < 5:
            anchors = page.locator(f"{feed_selector} a[href*='/maps/place/']")
            count = anchors.count()
            for i in range(count):
                href = anchors.nth(i).get_attribute("href")
                if href and href not in seen_set:
                    seen_set.add(href)
                    seen.append(href)

            if len(seen) >= max_results:
                break

            before = len(seen)
            page.locator(feed_selector).hover()
            page.mouse.wheel(0, 3000)
            page.wait_for_timeout(int(self.scroll_pause * 1000))

            # Detect the "end of list" marker Google appends to the feed.
            if page.get_by_text("You've reached the end of the list").count() > 0:
                # One last harvest, then stop.
                anchors = page.locator(f"{feed_selector} a[href*='/maps/place/']")
                for i in range(anchors.count()):
                    href = anchors.nth(i).get_attribute("href")
                    if href and href not in seen_set:
                        seen_set.add(href)
                        seen.append(href)
                break

            stagnant_rounds = stagnant_rounds + 1 if len(seen) == before else 0

        return seen[:max_results]

    def _scrape_place(self, page: Page, url: str) -> Place | None:
        """Open a place URL and parse its detail panel into a Place."""
        if not self._goto(page, url):
            return None
        try:
            page.wait_for_selector("h1", timeout=self.timeout)
        except PlaywrightTimeoutError:
            logger.warning("Detail panel never appeared for %s", url)
            return None

        place = Place(url=page.url)

        place.name = self._text(page, "h1")

        # Coordinates live in the URL after navigation.
        place.latitude, place.longitude = parse_latlng(page.url)

        # Rating and review count sit in the header region.
        place.rating = parse_float(self._attr(page, "div.F7nice span[aria-hidden='true']"))
        place.reviews = parse_review_count(
            self._attr(page, "div.F7nice span[aria-label*='review']", attr="aria-label")
        )

        # Category button next to the rating.
        place.category = self._text(page, "button[jsaction*='category']")

        # The info rows are keyed by aria-label / data-item-id.
        place.address = self._info(page, "address", "button[data-item-id='address']")
        place.website = self._info_href(page, "a[data-item-id='authority']")
        place.phone = self._info(
            page, "phone", "button[data-item-id^='phone']"
        )
        place.plus_code = self._info(
            page, "plus code", "button[data-item-id='oloc']"
        )

        return place

    # -- small parsing helpers ----------------------------------------------
    @staticmethod
    def _text(page: Page, selector: str) -> str:
        try:
            loc = page.locator(selector).first
            if loc.count() and loc.is_visible():
                return (loc.inner_text() or "").strip()
        except Exception:
            pass
        return ""

    @staticmethod
    def _attr(page: Page, selector: str, attr: str | None = None) -> str:
        try:
            loc = page.locator(selector).first
            if not loc.count():
                return ""
            if attr:
                return (loc.get_attribute(attr) or "").strip()
            return (loc.inner_text() or "").strip()
        except Exception:
            return ""

    def _info(self, page: Page, label: str, selector: str) -> str:
        """Read an info row, preferring its aria-label which holds clean text."""
        aria = self._attr(page, selector, attr="aria-label")
        if aria:
            return strip_label_prefix(aria, label)
        return self._text(page, selector)

    @staticmethod
    def _info_href(page: Page, selector: str) -> str:
        try:
            loc = page.locator(selector).first
            if loc.count():
                return (loc.get_attribute("href") or "").strip()
        except Exception:
            pass
        return ""
