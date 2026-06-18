"""Command-line interface for the business-listing scraper toolkit.

Examples:
    python -m google_maps_scraper "coffee shops in Berlin" -n 30 -o out.csv
    python -m google_maps_scraper "plumbers" --source yelp --location "Austin, TX"
    python -m google_maps_scraper "dentists" --source yellowpages \\
        --location "90210" --enrich-contacts -o dentists.json
"""

from __future__ import annotations

import argparse
import json
import logging
import sys

from .export import to_csv, to_json

logger = logging.getLogger(__name__)

SOURCES = ("maps", "yelp", "yellowpages")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="google_maps_scraper",
        description="Scrape public business listings from Google Maps, Yelp or "
        "Yellow Pages, optionally enriching them with contact details.",
    )
    parser.add_argument("query", help="Search term, e.g. 'pizza' or 'pizza near Rome'")
    parser.add_argument(
        "--source",
        choices=SOURCES,
        default="maps",
        help="Listing source to scrape (default: maps).",
    )
    parser.add_argument(
        "--location",
        default="",
        help="Location for yelp/yellowpages (e.g. 'Austin, TX' or '90210').",
    )
    parser.add_argument(
        "-n",
        "--max-results",
        type=int,
        default=50,
        help="Maximum number of places to scrape (default: 50).",
    )
    parser.add_argument(
        "-o",
        "--output",
        help="Output file. Format inferred from extension (.csv or .json). "
        "If omitted, results are printed to stdout as JSON.",
    )
    parser.add_argument(
        "--enrich-contacts",
        action="store_true",
        help="Visit each result's website to harvest public emails/phone "
        "numbers and fill in missing contact fields.",
    )
    parser.add_argument(
        "--headful",
        action="store_true",
        help="Run with a visible browser window (useful for debugging).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=30.0,
        help="Per-operation timeout in seconds (default: 30).",
    )
    parser.add_argument(
        "--scroll-pause",
        type=float,
        default=1.5,
        help="Seconds to wait between feed scrolls (default: 1.5).",
    )
    parser.add_argument(
        "--ignore-https-errors",
        action="store_true",
        help="Ignore TLS certificate errors (useful behind an intercepting "
        "corporate proxy). Use with caution.",
    )
    parser.add_argument(
        "--max-retries",
        type=int,
        default=3,
        help="Navigation attempts before giving up on a page (default: 3).",
    )
    parser.add_argument(
        "--retry-backoff",
        type=float,
        default=2.0,
        help="Exponential backoff base, in seconds, between retries (default: 2.0).",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable info-level logging (retries, warnings) to stderr.",
    )
    return parser


def _make_scraper(args):
    common = dict(
        headless=not args.headful,
        timeout=args.timeout,
        ignore_https_errors=args.ignore_https_errors,
        max_retries=args.max_retries,
        retry_backoff=args.retry_backoff,
    )
    if args.source == "maps":
        from .scraper import GoogleMapsScraper

        return GoogleMapsScraper(scroll_pause=args.scroll_pause, **common)
    if args.source == "yelp":
        from .yelp import YelpScraper

        return YelpScraper(**common)
    from .yellowpages import YellowPagesScraper

    return YellowPagesScraper(**common)


def _run_search(scraper, args):
    if args.source == "maps":
        yield from scraper.iter_search(args.query, max_results=args.max_results)
    else:
        yield from scraper.iter_search(
            args.query, args.location, max_results=args.max_results
        )


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )

    places = []
    with _make_scraper(args) as scraper:
        for place in _run_search(scraper, args):
            places.append(place)
            print(f"  [{len(places)}] {place.name or '(unknown)'}", file=sys.stderr)

    if not places:
        print("No results found.", file=sys.stderr)
        return 1

    if args.enrich_contacts:
        _enrich_contacts(places, args)

    if args.output:
        if args.output.lower().endswith(".csv"):
            to_csv(places, args.output)
        else:
            to_json(places, args.output)
        print(f"Wrote {len(places)} places to {args.output}", file=sys.stderr)
    else:
        print(json.dumps([p.to_dict() for p in places], ensure_ascii=False, indent=2))

    return 0


def _enrich_contacts(places, args) -> None:
    """Visit each place's website and fill in missing email/phone fields."""
    from .contacts import ContactScraper

    targets = [p for p in places if p.website]
    if not targets:
        return
    print(f"Enriching contacts for {len(targets)} website(s)...", file=sys.stderr)
    with ContactScraper(
        headless=not args.headful,
        timeout=args.timeout,
        ignore_https_errors=args.ignore_https_errors,
        max_retries=args.max_retries,
        retry_backoff=args.retry_backoff,
    ) as cs:
        for place in targets:
            try:
                found = cs.fetch(place.website)
            except Exception as exc:  # never let enrichment abort the run
                logger.warning("Contact enrichment failed for %s: %s", place.website, exc)
                continue
            if found["emails"] and not place.email:
                place.email = found["emails"][0]
            if found["phones"] and not place.phone:
                place.phone = found["phones"][0]
            place.extra.setdefault("emails", found["emails"])
            place.extra.setdefault("phones", found["phones"])


if __name__ == "__main__":
    raise SystemExit(main())
