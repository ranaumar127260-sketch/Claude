"""Command-line interface for the Google Maps scraper.

Usage:
    python -m google_maps_scraper "coffee shops in Berlin" -n 30 -o out.csv
"""

from __future__ import annotations

import argparse
import sys

from .export import to_csv, to_json
from .scraper import GoogleMapsScraper


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="google_maps_scraper",
        description="Scrape business listings from Google Maps search results.",
    )
    parser.add_argument("query", help="Search query, e.g. 'pizza near Rome'")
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
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    with GoogleMapsScraper(
        headless=not args.headful,
        timeout=args.timeout,
        scroll_pause=args.scroll_pause,
        ignore_https_errors=args.ignore_https_errors,
    ) as scraper:
        places = []
        for place in scraper.iter_search(args.query, max_results=args.max_results):
            places.append(place)
            print(f"  [{len(places)}] {place.name or '(unknown)'}", file=sys.stderr)

    if not places:
        print("No results found.", file=sys.stderr)
        return 1

    if args.output:
        if args.output.lower().endswith(".csv"):
            to_csv(places, args.output)
        else:
            to_json(places, args.output)
        print(f"Wrote {len(places)} places to {args.output}", file=sys.stderr)
    else:
        import json

        print(json.dumps([p.to_dict() for p in places], ensure_ascii=False, indent=2))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
