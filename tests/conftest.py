"""Lightweight fakes that emulate the slice of the Playwright API the scraper
uses, so the scraping logic can be tested without launching a real browser.
"""

from __future__ import annotations

import pytest

# The scraper module imports Playwright at import time; skip the whole suite of
# scraper tests gracefully if it isn't installed.
pytest.importorskip("playwright")

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError  # noqa: E402


class FakeElement:
    """Stand-in for a Playwright locator handle (``.first``)."""

    def __init__(self, text="", attrs=None, visible=True, exists=True):
        self._text = text
        self._attrs = attrs or {}
        self._visible = visible
        self._exists = exists

    def count(self):
        return 1 if self._exists else 0

    def is_visible(self, timeout=None):
        return self._exists and self._visible

    def inner_text(self):
        return self._text

    def get_attribute(self, name):
        return self._attrs.get(name)

    def click(self):
        pass

    def hover(self):
        pass


class FakeLocator:
    def __init__(self, elements):
        self._elements = list(elements)

    @property
    def first(self):
        return self._elements[0] if self._elements else FakeElement(exists=False)

    def count(self):
        return len(self._elements)

    def nth(self, index):
        return self._elements[index]

    def is_visible(self, timeout=None):
        return self.first.is_visible(timeout=timeout)

    def hover(self):
        pass

    def click(self):
        self.first.click()


class FakeMouse:
    def __init__(self):
        self.wheel_calls = []

    def wheel(self, dx, dy):
        self.wheel_calls.append((dx, dy))


class FakePage:
    """Minimal page driven by selector/text maps registered up front."""

    def __init__(self, url="", selectors=None, texts=None, goto_errors=0, error=None):
        self.url = url
        self._selectors = selectors or {}
        self._texts = texts or {}
        self.mouse = FakeMouse()
        self.goto_calls = []
        self.closed = False
        # For retry tests: raise `error` on the first `goto_errors` goto calls.
        self._goto_errors = goto_errors
        self._error = error

    def goto(self, url, wait_until=None):
        self.goto_calls.append(url)
        if len(self.goto_calls) <= self._goto_errors:
            raise self._error
        if url:
            self.url = url

    def wait_for_selector(self, selector, timeout=None):
        elements = self._selectors.get(selector)
        if not elements:
            raise PlaywrightTimeoutError(f"selector not found: {selector}")
        return elements[0]

    def wait_for_timeout(self, ms):
        pass

    def locator(self, selector):
        return FakeLocator(self._selectors.get(selector, []))

    def get_by_text(self, text):
        return FakeLocator([FakeElement()] * self._texts.get(text, 0))

    def close(self):
        self.closed = True


@pytest.fixture
def fake_element():
    return FakeElement
