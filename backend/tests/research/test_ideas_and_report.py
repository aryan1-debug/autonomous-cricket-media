from datetime import date, datetime, timedelta, timezone
import json

from cricket_media.research.ideas import build_daily_opportunities
from cricket_media.research.models import (
    Article,
    HistoricalInnings,
    HistoricalMatch,
    TrendObservation,
    TopicCategory,
)
from cricket_media.research.report import render_daily_report
from cricket_media.research.storage import ResearchStore


def _article(source_name: str, url: str, title: str, now: datetime) -> Article:
    return Article(
        source_name=source_name,
        feed_url=f"https://{source_name.casefold()}.example.test/feed.xml",
        title=title,
        url=url,
        summary="TEST FIXTURE: synthetic article summary.",
        published_at=now - timedelta(hours=4),
        published_at_raw=(now - timedelta(hours=4)).isoformat(),
        fetched_at=now,
    )


def test_daily_ideas_merge_duplicates_keep_sources_and_report_unavailable_trends(
    tmp_path,
) -> None:
    report_day = date(2026, 1, 2)
    now = datetime(2026, 1, 2, 12, tzinfo=timezone.utc)
    with ResearchStore(tmp_path / "research.sqlite3") as store:
        feed_a = store.upsert_feed(
            _feed("Test Source A", "https://a.example.test/feed.xml")
        )
        feed_b = store.upsert_feed(
            _feed("Test Source B", "https://b.example.test/feed.xml")
        )
        first = _article(
            "Test Source A",
            "https://a.example.test/story/one",
            "India's record victory over Australia",
            now,
        )
        article_id = store.save_article(
            feed_a, first, "records", ("Australia", "India")
        )
        second = _article(
            "Test Source B",
            "https://b.example.test/story/two",
            "India record victory over Australia",
            now,
        )
        duplicate_id = store.find_duplicate_article(
            "India record victory over Australia",
            second.published_at,
            exclude_url=second.url,
        )
        store.save_article(
            feed_b,
            second,
            "records",
            ("Australia", "India"),
            duplicate_of=duplicate_id,
        )

        opportunities = build_daily_opportunities(
            store, report_day, now=now, limit=20
        )
        assert len(opportunities) == 1
        opportunity = opportunities[0]
        assert opportunity.category == TopicCategory.RECORDS
        assert len(opportunity.source_urls) == 2
        assert opportunity.score_components["trends_available"] == 0.0
        assert "No supported Google Trends signal" in opportunity.evidence_note
        assert store.article_count() == 2
        assert store.article_by_id(article_id)["duplicate_of"] is None


def test_historical_ideas_are_explicitly_archive_scoped(tmp_path) -> None:
    now_date = date(2026, 1, 2)
    match = HistoricalMatch(
        match_id="TEST-MATCH-1",
        match_date="2010-03-04",
        match_type="T20",
        gender="female",
        teams=("TEST A", "TEST B"),
        players=("TEST Player",),
        venue="Synthetic test venue",
        source_archive="synthetic.zip",
        source_url="https://cricsheet.org/downloads/",
        dataset_version="TEST-FIXTURE",
    )
    innings = HistoricalInnings(
        match_id=match.match_id,
        innings_number=1,
        team="TEST A",
        total_runs=150,
        wickets=4,
        legal_balls=120,
    )
    with ResearchStore(tmp_path / "research.sqlite3") as store:
        store.save_historical_match(match, (innings,))
        opportunities = build_daily_opportunities(
            store,
            now_date,
            now=datetime(2026, 1, 2, tzinfo=timezone.utc),
        )

    assert len(opportunities) == 1
    opportunity = opportunities[0]
    assert opportunity.evidence_kind.value == "historical"
    assert "Historical" in opportunity.title
    assert "not a verified all-time world record" in opportunity.evidence_note
    assert "Not live match data" in opportunity.evidence_note


def test_report_is_empty_when_no_evidence_and_includes_source_links_when_present(
    tmp_path,
) -> None:
    report_day = date(2026, 1, 2)
    output = tmp_path / "reports" / "daily.md"
    with ResearchStore(tmp_path / "research.sqlite3") as store:
        assert render_daily_report(store, report_day, output) == 0
        empty_report = output.read_text(encoding="utf-8")
        assert "No qualifying opportunities" in empty_report

        feed_key = store.upsert_feed(
            _feed("Test Source", "https://source.example.test/feed.xml")
        )
        article = _article(
            "Test Source",
            "https://source.example.test/story/1",
            "TEST FIXTURE: India cricket squad update",
            datetime(2026, 1, 2, 12, tzinfo=timezone.utc),
        )
        store.save_article(feed_key, article, "news", ("India",))
        build_daily_opportunities(
            store,
            report_day,
            now=datetime(2026, 1, 2, 12, tzinfo=timezone.utc),
        )
        assert render_daily_report(store, report_day, output) == 1
        rendered = output.read_text(encoding="utf-8")

    assert "https://source.example.test/story/1" in rendered
    assert "not a fact-check" in rendered
    assert "news/trend score" in rendered


def test_trend_score_uses_only_recent_matching_manual_india_signal(tmp_path) -> None:
    report_day = date(2026, 1, 2)
    now = datetime(2026, 1, 2, 12, tzinfo=timezone.utc)
    with ResearchStore(tmp_path / "research.sqlite3") as store:
        feed_key = store.upsert_feed(
            _feed("Test Source", "https://source.example.test/feed.xml")
        )
        article = _article(
            "Test Source",
            "https://source.example.test/story/1",
            "India cricket squad announced",
            now,
        )
        store.save_article(feed_key, article, "news", ("India",))
        store.save_trend_observation(
            TrendObservation(
                query="India cricket",
                period="2026-01-01",
                interest=60,
                geography="IN",
                source_mode="manual_csv_export",
                source_url="https://trends.google.com/trends/explore?q=India+cricket&geo=IN",
                imported_at=now,
            )
        )
        store.save_trend_observation(
            TrendObservation(
                query="India cricket",
                period="2025-11-01",
                interest=100,
                geography="IN",
                source_mode="manual_csv_export",
                source_url="https://trends.google.com/trends/explore?q=India+cricket&geo=IN",
                imported_at=now,
            )
        )

        opportunities = build_daily_opportunities(store, report_day, now=now)

    assert opportunities[0].score_components["trends_interest"] == 15.0
    assert opportunities[0].score_components["trends_available"] == 1.0


def _feed(name: str, url: str):
    from cricket_media.research.models import RSSFeed

    return RSSFeed(
        name=name,
        url=url,
        terms_url="https://example.test/terms",
        commercial_use_allowed=True,
    )
