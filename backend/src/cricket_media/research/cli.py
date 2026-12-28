import argparse
import sys
import urllib.error
import xml.etree.ElementTree as ET
import zipfile
from datetime import date, datetime, timezone
from pathlib import Path

from cricket_media.config import settings
from cricket_media.research.cricsheet import ingest_archive
from cricket_media.research.ideas import build_daily_opportunities
from cricket_media.research.models import RSSFeed
from cricket_media.research.report import render_daily_report
from cricket_media.research.rss import (
    FeedRateLimitError,
    collect_feed,
    parse_feed_configuration,
)
from cricket_media.research.storage import ResearchStore
from cricket_media.research.trends import import_manual_csv
from cricket_media.video.production import produce_short


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Cricket research engine")
    parser.add_argument(
        "--db",
        default=settings.research_database_path,
        help="SQLite database path (default: CRICKET_RESEARCH_DATABASE_PATH).",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser(
        "collect-rss",
        help="Collect from explicitly configured, terms-approved RSS feeds.",
    )

    run_parser = commands.add_parser(
        "run",
        help="Collect configured RSS feeds and generate today's report.",
    )
    run_parser.add_argument("--date", type=_parse_date, default=date.today())

    cricsheet_parser = commands.add_parser(
        "ingest-cricsheet",
        help="Ingest a manually downloaded Cricsheet JSON ZIP archive.",
    )
    cricsheet_parser.add_argument("--archive", required=True)
    cricsheet_parser.add_argument(
        "--confirm-terms",
        action="store_true",
        help="Confirm that the archive's current license and attribution terms were reviewed.",
    )

    trends_parser = commands.add_parser(
        "import-trends",
        help="Import a manually exported Google Trends CSV.",
    )
    trends_parser.add_argument("--csv", required=True)
    trends_parser.add_argument("--query", required=True)
    trends_parser.add_argument("--geography", default="IN")

    report_parser = commands.add_parser(
        "report",
        help="Generate the top-20 report from stored, source-backed research.",
    )
    report_parser.add_argument("--date", type=_parse_date, default=date.today())
    report_parser.add_argument("--output")

    short_parser = commands.add_parser(
        "make-short", help="Create a review-ready MP4 package from a stored research opportunity."
    )
    short_parser.add_argument("--date", type=_parse_date, default=date.today())
    short_parser.add_argument("--index", type=int, default=0, help="1-based opportunity rank; 0 selects a date-rotating rank.")
    short_parser.add_argument("--output-dir", default="output/short")
    short_parser.add_argument("--voice", default="en-in", help="Installed eSpeak voice name (used when Piper is not configured).")
    short_parser.add_argument("--music", help="Optional local, rights-cleared background music file (WAV/MP3/AAC).")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        with ResearchStore(args.db) as store:
            if args.command == "collect-rss":
                return _collect_rss(store)
            if args.command == "run":
                errors = _collect_configured_feeds(store)
                _write_report(store, args.date, None)
                return 1 if errors else 0
            if args.command == "ingest-cricsheet":
                result = ingest_archive(
                    args.archive,
                    store,
                    terms_confirmed=args.confirm_terms,
                )
                print(
                    f"Ingested {result.matches_ingested} historical matches and "
                    f"{result.innings_ingested} innings from {result.archive_name}."
                )
                return 0
            if args.command == "import-trends":
                count = import_manual_csv(
                    args.csv,
                    args.query,
                    store,
                    geography=args.geography,
                )
                print(f"Imported {count} manual Google Trends observations.")
                return 0
            if args.command == "report":
                _write_report(store, args.date, args.output)
                return 0
            if args.command == "make-short":
                if args.index < 0:
                    raise ValueError("Opportunity index must be 0 or greater.")
                rows = store.opportunities_for_date(args.date.isoformat(), limit=20)
                if not rows:
                    raise ValueError("No research opportunities stored for this date. Run research first.")
                selected_index = (
                    ((args.date.timetuple().tm_yday - 1) % len(rows)) + 1
                    if args.index == 0
                    else args.index
                )
                if selected_index > len(rows):
                    raise ValueError(f"Only {len(rows)} opportunities are available for this date.")
                print(f"Selected opportunity {selected_index} of {len(rows)} for {args.date.isoformat()}.")
                paths = produce_short(rows[selected_index - 1], args.output_dir, voice=args.voice, music_path=args.music)
                for name, path in paths.items():
                    print(f"{name}: {path.resolve()}")
                print("Review this MP4 and verify every factual claim before publishing.")
                return 0
    except (
        OSError,
        ValueError,
        zipfile.BadZipFile,
        RuntimeError,
    ) as exc:
        print(f"Research command failed: {exc}", file=sys.stderr)
        return 2
    return 2


def _collect_rss(store: ResearchStore) -> int:
    feeds = parse_feed_configuration(settings.rss_feeds_json)
    if not feeds:
        print(
            "No RSS feeds configured. Add only feeds whose terms permit the intended use.",
            file=sys.stderr,
        )
        return 2
    errors = _collect_feeds(store, feeds)
    return 1 if errors else 0


def _collect_configured_feeds(store: ResearchStore) -> int:
    feeds = parse_feed_configuration(settings.rss_feeds_json)
    if not feeds:
        print(
            "No RSS feeds configured; skipped network collection and used stored evidence only."
        )
        return 0
    return _collect_feeds(store, feeds)


def _collect_feeds(store: ResearchStore, feeds: tuple[RSSFeed, ...]) -> int:
    errors = 0
    for feed in feeds:
        try:
            result = collect_feed(feed, store)
        except (
            FeedRateLimitError,
            urllib.error.URLError,
            TimeoutError,
            ET.ParseError,
            ValueError,
        ) as exc:
            errors += 1
            print(f"RSS collection failed for {feed.name}: {exc}", file=sys.stderr)
            continue
        print(
            f"{feed.name}: fetched {result.fetched_count}, stored "
            f"{result.stored_count}, next poll in {result.next_poll_seconds}s."
        )
    return errors


def _write_report(
    store: ResearchStore, report_date: date, output: str | None
) -> Path:
    now = datetime.now(timezone.utc)
    opportunities = build_daily_opportunities(store, report_date, now=now)
    destination = Path(output) if output else Path("reports") / f"research-{report_date.isoformat()}.md"
    rendered_count = render_daily_report(store, report_date, destination)
    print(
        f"Generated {destination} with {rendered_count} source-backed opportunities "
        f"(found {len(opportunities)} candidates)."
    )
    return destination


def _parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Use an ISO date in YYYY-MM-DD format.") from exc


if __name__ == "__main__":
    raise SystemExit(main())
