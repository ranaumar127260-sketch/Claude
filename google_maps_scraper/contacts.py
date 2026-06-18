"""Visit a business website and harvest its public contact details.

Pairs with the directory scrapers: a Google Maps / Yelp / Yellow Pages listing
usually exposes a website but not an email, so this fills the gap by loading the
site (and optionally its /contact page) and scanning for emails and phones.
"""

from __future__ import annotations

import logging
from urllib.parse import urljoin

from playwright.sync_api import Page

from .base import BrowserScraper
from .extractors import extract_emails, extract_phones

logger = logging.getLogger(__name__)

# Pages most likely to carry contact info, tried in order after the homepage.
CONTACT_PATHS = ("contact", "contact-us", "about", "about-us", "impressum")


class ContactScraper(BrowserScraper):
    """Scrape emails and phone numbers from a website's public pages."""

    def fetch(self, url: str, follow_contact_pages: bool = True) -> dict[str, list[str]]:
        """Return ``{"emails": [...], "phones": [...]}`` harvested from `url`."""
        page = self._new_page()
        try:
            emails: list[str] = []
            phones: list[str] = []
            self._harvest(page, url, emails, phones)

            if follow_contact_pages:
                for path in CONTACT_PATHS:
                    target = urljoin(url if url.endswith("/") else url + "/", path)
                    self._harvest(page, target, emails, phones)

            return {
                "emails": _dedup(emails),
                "phones": _dedup(phones),
            }
        finally:
            page.close()

    def _harvest(self, page: Page, url: str, emails: list[str], phones: list[str]) -> None:
        if not self._goto(page, url):
            return
        # mailto:/tel: links are the most reliable signal.
        for href in self._collect_hrefs(page, "a[href^='mailto:']"):
            emails.extend(extract_emails(href.split("mailto:", 1)[-1]))
        for href in self._collect_hrefs(page, "a[href^='tel:']"):
            phones.extend(extract_phones(href.split("tel:", 1)[-1]))
        # Fall back to scanning the visible page text.
        text = self._page_text(page)
        emails.extend(extract_emails(text))
        phones.extend(extract_phones(text))

    @staticmethod
    def _collect_hrefs(page: Page, selector: str) -> list[str]:
        hrefs: list[str] = []
        try:
            loc = page.locator(selector)
            for i in range(loc.count()):
                href = loc.nth(i).get_attribute("href")
                if href:
                    hrefs.append(href)
        except Exception:
            pass
        return hrefs


def _dedup(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out
