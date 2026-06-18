"""Extract contact details (emails, phone numbers) from page text or HTML.

These are pure functions plus a small browser-backed helper that visits a
business website and harvests its public contact info — useful for enriching
the listings scraped from a directory (Google Maps, Yelp, Yellow Pages), which
typically expose a website but not always an email.

Intended for collecting *business* contact details that a site publishes
publicly. Respect each site's terms and applicable privacy/anti-spam law
(GDPR, CAN-SPAM, etc.) before contacting anyone.
"""

from __future__ import annotations

import logging
import re
from html import unescape

logger = logging.getLogger(__name__)

# Email: deliberately conservative to avoid matching version strings, image
# sprites ("logo@2x.png"), etc.
_EMAIL_RE = re.compile(
    r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"
)

# Phone: international-ish. Matches optional +country code then 7-14 digits with
# common separators (spaces, dashes, dots, parens).
_PHONE_RE = re.compile(
    r"(?<![\w.])(\+?\d{1,3}[\s.\-]?)?(\(?\d{2,4}\)?[\s.\-]?){2,4}\d{2,4}(?![\w])"
)

# Obvious non-contact emails we never want to surface.
_EMAIL_BLOCKLIST_SUFFIXES = (
    ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".js", ".css",
)
_EMAIL_BLOCKLIST_DOMAINS = (
    "example.com", "sentry.io", "wixpress.com", "domain.com", "email.com",
)


def extract_emails(text: str | None) -> list[str]:
    """Return a de-duplicated, lower-cased list of plausible emails in `text`."""
    if not text:
        return []
    text = unescape(text)
    # Decode common obfuscations: "name [at] domain [dot] com".
    text = re.sub(r"\s*\[?\(?\s*at\s*\)?\]?\s*", "@", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*\[?\(?\s*dot\s*\)?\]?\s*", ".", text, flags=re.IGNORECASE)

    found: list[str] = []
    seen: set[str] = set()
    for match in _EMAIL_RE.findall(text):
        email = match.lower().strip(".")
        if email in seen:
            continue
        if email.endswith(_EMAIL_BLOCKLIST_SUFFIXES):
            continue
        domain = email.rsplit("@", 1)[-1]
        if domain in _EMAIL_BLOCKLIST_DOMAINS:
            continue
        seen.add(email)
        found.append(email)
    return found


def _digit_count(value: str) -> int:
    return sum(c.isdigit() for c in value)


def extract_phones(text: str | None) -> list[str]:
    """Return a de-duplicated list of plausible phone numbers in `text`.

    Whitespace is collapsed; results keep their original formatting. Candidates
    with fewer than 7 or more than 15 digits are discarded (E.164 bounds).
    """
    if not text:
        return []
    text = unescape(text)
    found: list[str] = []
    seen: set[str] = set()
    for match in _PHONE_RE.finditer(text):
        raw = match.group(0).strip()
        digits = _digit_count(raw)
        if digits < 7 or digits > 15:
            continue
        normalized = re.sub(r"\s+", " ", raw)
        # De-dupe on the digit sequence so "(030) 1234" == "030 1234".
        key = re.sub(r"\D", "", normalized)
        if key in seen:
            continue
        seen.add(key)
        found.append(normalized)
    return found


def extract_contacts(text: str | None) -> dict[str, list[str]]:
    """Convenience wrapper returning both emails and phones."""
    return {"emails": extract_emails(text), "phones": extract_phones(text)}
