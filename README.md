# Business Listing Scraper

A Python web-scraping toolkit for **public business listings**. It drives a real
headless Chromium browser via [Playwright](https://playwright.dev/python/) to
load, scroll and parse JavaScript-rendered pages.

**Sources**
- **Google Maps** — name, category, address, phone, website, rating, review
  count, plus code, latitude/longitude and the canonical Maps URL.
- **Yelp** — business cards from search results (name, rating, reviews,
  category, address, listing URL).
- **Yellow Pages** — result cards (name, phone, address, category, website).

**Contact extraction** — a website contact harvester (and standalone
email/phone extractors) that pulls publicly listed emails and phone numbers
from a business's own site to fill in details a directory doesn't expose.

## Installation

```bash
pip install -r requirements.txt
playwright install chromium      # one-time browser download
```

## Usage

### Command line

```bash
# Google Maps (default source) -> JSON to stdout
python -m google_maps_scraper "coffee shops in Berlin" -n 30

# Yelp, with a separate location
python -m google_maps_scraper "plumbers" --source yelp --location "Austin, TX" -n 40

# Yellow Pages -> CSV, enriching each result with emails/phones from its website
python -m google_maps_scraper "dentists" --source yellowpages --location 90210 \
    --enrich-contacts -o dentists.csv
```

| Flag | Description | Default |
|------|-------------|---------|
| `query` | Search term (positional) | — |
| `--source` | `maps`, `yelp`, or `yellowpages` | `maps` |
| `--location` | Location for yelp/yellowpages | `""` |
| `--enrich-contacts` | Visit each website to harvest public emails/phones | off |
| `-n, --max-results` | Max places to scrape | `50` |
| `-o, --output` | Output file (`.csv` or `.json`) | stdout JSON |
| `--headful` | Show the browser window | off |
| `--timeout` | Per-operation timeout (seconds) | `30` |
| `--scroll-pause` | Pause between feed scrolls (seconds) | `1.5` |
| `--max-retries` | Navigation attempts before giving up on a page | `3` |
| `--retry-backoff` | Exponential backoff base (seconds) between retries | `2.0` |
| `--ignore-https-errors` | Ignore TLS errors (e.g. behind a proxy) | off |
| `-v, --verbose` | Info-level logging (retries/warnings) to stderr | off |

### As a library

```python
from google_maps_scraper import GoogleMapsScraper, YelpScraper, YellowPagesScraper
from google_maps_scraper.export import to_csv

with GoogleMapsScraper(headless=True) as scraper:
    places = scraper.search("bookshops in Lisbon", max_results=20)

with YelpScraper() as scraper:
    places = scraper.search("plumbers", "Austin, TX", max_results=30)

to_csv(places, "results.csv")
```

Contact extraction works standalone or against a live site:

```python
from google_maps_scraper import extract_emails, extract_phones, ContactScraper

extract_emails("Reach us at hello [at] acme [dot] com")  # -> ['hello@acme.com']

with ContactScraper() as cs:
    print(cs.fetch("https://example-business.com"))
    # {'emails': [...], 'phones': [...]}
```

## How it works

1. Navigates to the Google Maps search URL for your query and dismisses the
   cookie-consent interstitial if present.
2. Scrolls the results `feed` panel, collecting unique place links until it
   reaches `max_results` or the end-of-list marker.
3. Opens each place and parses the detail panel (header, info rows) plus the
   coordinates embedded in the page URL.

## Scope

This toolkit targets **public business listings and the contact details
businesses publish on their own websites**. It intentionally does **not**
include scrapers for personal social-media profiles or group membership
(Facebook profiles/groups, Instagram, etc.): those require circumventing login
walls and collect personal data about individuals, which raises privacy and
Terms-of-Service issues this project won't help with. For social platform data,
use the official, consent-based APIs (e.g. the
[Facebook Graph API](https://developers.facebook.com/docs/graph-api/) and
[Instagram Graph API](https://developers.facebook.com/docs/instagram-platform)).

## Notes & limitations

- **Use responsibly.** Scraping Google Maps, Yelp or Yellow Pages may conflict
  with their Terms of Service. This project is intended for educational and
  personal use. Respect applicable laws, rate limits and robots policies, and
  prefer official APIs — the
  [Google Places API](https://developers.google.com/maps/documentation/places/web-service/overview),
  [Yelp Fusion API](https://docs.developer.yelp.com/docs/fusion-intro) — for
  production or commercial use.
- When collecting emails/phone numbers, comply with anti-spam and privacy law
  (GDPR, CAN-SPAM, etc.) before contacting anyone.
- These sites change their markup frequently; the CSS selectors in
  `scraper.py`, `yelp.py` and `yellowpages.py` may need updating over time.
- Keep request volume modest and pauses reasonable to avoid being
  rate-limited or blocked.

## Reliability

Page loads are wrapped in a retry loop with exponential backoff
(`--max-retries`, `--retry-backoff`), so transient navigation timeouts or
network blips don't abort a whole run. Failed retries are logged (run with
`-v` to see them) and the place is skipped rather than crashing the scrape.

## Development

```bash
pip install -e ".[dev]"   # installs the package plus pytest
pytest                    # run the test suite
```

The parsing logic lives in `parsing.py` as pure, Playwright-free functions, and
the test suite drives the scraper with fake page objects (`tests/conftest.py`),
so the full suite runs in well under a second without launching a browser.

## Project layout

```
google_maps_scraper/
├── __init__.py      # package exports (lazy scraper imports)
├── __main__.py      # `python -m google_maps_scraper`
├── cli.py           # argparse command-line interface (--source, --enrich-contacts)
├── base.py          # BrowserScraper: shared Playwright lifecycle + retry/backoff
├── models.py        # Place dataclass
├── parsing.py       # pure parsing helpers (no Playwright)
├── extractors.py    # pure email/phone extraction
├── scraper.py       # Google Maps scraper
├── yelp.py          # Yelp scraper
├── yellowpages.py   # Yellow Pages scraper
├── contacts.py      # ContactScraper: harvest emails/phones from a website
└── export.py        # CSV / JSON writers

tests/               # pytest suite driven by fake pages
pyproject.toml       # packaging + console-script entry point
```
