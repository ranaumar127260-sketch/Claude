"""Shared Playwright browser plumbing for the scrapers.

`BrowserScraper` owns the browser lifecycle (launch, context, teardown), the
retry-with-backoff navigation helper and the small DOM-reading helpers that
every concrete scraper reuses. Source-specific scrapers subclass it.
"""

from __future__ import annotations

import logging
import time

from playwright.sync_api import (
    Error as PlaywrightError,
    Page,
    TimeoutError as PlaywrightTimeoutError,
    sync_playwright,
)

logger = logging.getLogger(__name__)

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)


class BrowserScraper:
    """Base class managing a headless Chromium session via Playwright."""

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
    def __enter__(self):
        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch(headless=self.headless)
        self._context = self._browser.new_context(
            locale=self.locale,
            user_agent=DEFAULT_USER_AGENT,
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

    def _new_page(self) -> Page:
        if self._context is None:
            raise RuntimeError(
                "Scraper not started. Use it as a context manager: "
                "`with <Scraper>() as s: ...`"
            )
        return self._context.new_page()

    # -- navigation ----------------------------------------------------------
    def _goto(self, page: Page, url: str) -> bool:
        """Navigate to `url`, retrying with exponential backoff on failure."""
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

    # -- DOM-reading helpers -------------------------------------------------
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

    @staticmethod
    def _href(page: Page, selector: str) -> str:
        try:
            loc = page.locator(selector).first
            if loc.count():
                return (loc.get_attribute("href") or "").strip()
        except Exception:
            pass
        return ""

    @staticmethod
    def _page_text(page: Page) -> str:
        """Return the visible text of the whole page (best effort)."""
        try:
            return page.locator("body").inner_text() or ""
        except Exception:
            return ""
