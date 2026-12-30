import argparse
import json
import sys
import urllib.error
import xml.etree.ElementTree as ET
import zipfile
from datetime import date, datetime, timezone
from pathlib import Path

from cricket_media.config import settings
from cricket_media.research.cricsheet import ingest_archive
from cricket_media.research.deduplication import normalize_title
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
from cricket_media.video.long_story import produce_long_story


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

    long_parser = commands.add_parser("make-long", help="Create an animated Hindi long-form story from historical cricket data.")
    long_parser.add_argument("--date", type=_parse_date, default=date.today())
    long_parser.add_argument("--output-dir", default="output/long")
    long_parser.add_argument("--voice", default="hi")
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
                history_path = Path("data/topic_history.json")
                history = _load_topic_history(history_path)
                used = {item.get("fingerprint") for item in history if isinstance(item, dict) and item.get("format", "short") == "short"}
                fresh_rows = [row for row in rows if _topic_fingerprint(row["title"]) not in used]
                india_rows = [row for row in fresh_rows if _is_india_cricket_topic(row)]
                if india_rows:
                    fresh_rows = india_rows
                if not fresh_rows:
                    raise ValueError("All today's research opportunities have already been used. No duplicate Short was rendered.")
                if args.index == 0:
                    selected = fresh_rows[0]
                else:
                    if args.index > len(fresh_rows):
                        raise ValueError(f"Only {len(fresh_rows)} unused opportunities are available; requested rank {args.index}.")
                    selected = fresh_rows[args.index - 1]
                fingerprint = _topic_fingerprint(selected["title"])
                print(f"Selected a fresh topic for {args.date.isoformat()}; {len(fresh_rows)} unused opportunities remain.")
                paths = produce_short(selected, args.output_dir, voice=args.voice, music_path=args.music)
                history.append({
                    "fingerprint": fingerprint,
                    "title": str(selected["title"]),
                    "used_on": args.date.isoformat(),
                    "evidence_kind": str(selected["evidence_kind"]),
                })
                _save_topic_history(history_path, history)
                print(f"Permanent topic history updated: {history_path}")
                for name, path in paths.items():
                    print(f"{name}: {path.resolve()}")
                print("Review this MP4 and verify every factual claim before publishing.")
                return 0
            if args.command == "make-long":
                rows = store.opportunities_for_date(args.date.isoformat(), limit=20)
                history_path = Path("data/topic_history.json")
                history = _load_topic_history(history_path)
                used = {item.get("fingerprint") for item in history if isinstance(item, dict) and item.get("format") == "long"}
                fresh_rows = [row for row in rows if row["evidence_kind"] == "historical" and _topic_fingerprint(row["title"]) not in used]
                if not fresh_rows:
                    raise ValueError("No unused historical innings available for a long-form story today.")
                selected = fresh_rows[0]
                paths = produce_long_story(selected, args.output_dir, voice=args.voice)
                history.append({
                    "fingerprint": _topic_fingerprint(selected["title"]),
                    "title": str(selected["title"]),
                    "used_on": args.date.isoformat(),
                    "evidence_kind": str(selected["evidence_kind"]),
                    "format": "long",
                })
                _save_topic_history(history_path, history)
                print("Animated long-form cricket story rendered; no raw photos were used.")
                for name, path in paths.items():
                    print(f"{name}: {path.resolve()}")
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


def _is_india_cricket_topic(row) -> bool:
    """Keep daily Shorts anchored to India, Indian players, or IPL franchises."""
    title = str(row["title"]).casefold()
    try:
        entities = json.loads(row["entities_json"])
    except (KeyError, TypeError, json.JSONDecodeError):
        entities = []
    terms = [str(item).casefold() for item in entities] + [title]
    indian_terms = (
        "india", "indian", "ipl", "mumbai indians", "chennai super kings",
        "royal challengers", "kolkata knight riders", "rajasthan royals",
        "sunrisers hyderabad", "delhi capitals", "punjab kings",
        "lucknow super giants", "gujarat titans", "hardik pandya",
        "virat kohli", "rohit sharma", "jasprit bumrah", "ms dhoni",
        "sachin tendulkar", "shubman gill", "ravindra jadeja",
    )
    return any(term in value for value in terms for term in indian_terms)


def _topic_fingerprint(title: str) -> str:
    import hashlib
    normalized = normalize_title(title)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _load_topic_history(path: Path) -> list[dict]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Topic history file is unreadable: {path}") from exc
    if not isinstance(data, list):
        raise ValueError("Topic history must be a JSON list; refusing to overwrite it.")
    return [item for item in data if isinstance(item, dict)]


def _save_topic_history(path: Path, history: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    try:
        temporary.write_text(json.dumps(history, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(path)
    finally:
        if temporary.exists():
            temporary.unlink()


def _parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Use an ISO date in YYYY-MM-DD format.") from exc


if __name__ == "__main__":
    raise SystemExit(main())
