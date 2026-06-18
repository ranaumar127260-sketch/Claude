# Google Maps Scraper

A Python web scraper that extracts business listings from Google Maps search
results. Because Google Maps renders its content client-side, this tool drives a
real headless Chromium browser via [Playwright](https://playwright.dev/python/)
to load, scroll and parse the results feed.

For each place it collects: name, category, address, phone, website, rating,
review count, plus code, latitude/longitude and the canonical Maps URL.

## Installation

```bash
pip install -r requirements.txt
playwright install chromium      # one-time browser download
```

## Usage

### Command line

```bash
# Print results as JSON to stdout
python -m google_maps_scraper "coffee shops in Berlin" -n 30

# Save to CSV
python -m google_maps_scraper "dentists in Austin TX" -n 50 -o dentists.csv

# Save to JSON, with a visible browser window for debugging
python -m google_maps_scraper "ramen near Shibuya" -o ramen.json --headful
```

| Flag | Description | Default |
|------|-------------|---------|
| `query` | Search query (positional) | — |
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
from google_maps_scraper import GoogleMapsScraper
from google_maps_scraper.export import to_csv

with GoogleMapsScraper(headless=True) as scraper:
    places = scraper.search("bookshops in Lisbon", max_results=20)

for place in places:
    print(place.name, place.rating, place.address)

to_csv(places, "bookshops.csv")
```

`iter_search` yields results lazily if you want to process them as they arrive:

```python
with GoogleMapsScraper() as scraper:
    for place in scraper.iter_search("gyms in Denver", max_results=100):
        print(place.name)
```

## How it works

1. Navigates to the Google Maps search URL for your query and dismisses the
   cookie-consent interstitial if present.
2. Scrolls the results `feed` panel, collecting unique place links until it
   reaches `max_results` or the end-of-list marker.
3. Opens each place and parses the detail panel (header, info rows) plus the
   coordinates embedded in the page URL.

## Notes & limitations

- **Use responsibly.** Scraping Google Maps may conflict with Google's Terms of
  Service. This project is intended for educational and personal use. Respect
  applicable laws, rate limits and robots policies, and prefer the official
  [Google Places API](https://developers.google.com/maps/documentation/places/web-service/overview)
  for production or commercial use.
- Google frequently changes its markup. The CSS/aria selectors in
  `scraper.py` may need updating over time.
- Keep request volume modest and the `--scroll-pause` reasonable to avoid being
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
├── __init__.py     # package exports (lazy scraper import)
├── __main__.py     # `python -m google_maps_scraper`
├── cli.py          # argparse command-line interface
├── models.py       # Place dataclass
├── parsing.py      # pure parsing helpers (no Playwright)
├── scraper.py      # Playwright-based scraper core (with retry/backoff)
└── export.py       # CSV / JSON writers

tests/              # pytest suite driven by fake pages
pyproject.toml      # packaging + console-script entry point
```
