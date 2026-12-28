from datetime import datetime, timedelta, timezone

import pytest

from cricket_media.research.scoring import (
    score_historical_entry,
    score_news_topic,
)


def test_news_score_is_transparent_and_uses_only_observed_signals() -> None:
    now = datetime(2026, 1, 2, 12, tzinfo=timezone.utc)
    score, components = score_news_topic(
        published_at=now - timedelta(hours=24),
        source_count=2,
        trends_interest=80,
        india_relevant=True,
        previously_covered=False,
        now=now,
    )

    assert components["recency"] == pytest.approx(16.67, abs=0.01)
    assert components["corroboration"] == pytest.approx(13.33, abs=0.01)
    assert components["trends_interest"] == 20.0
    assert components["signal_coverage"] == 100.0
    assert score == pytest.approx(80.0, abs=0.02)


def test_missing_trends_or_publication_date_are_not_fabricated() -> None:
    score, components = score_news_topic(
        published_at=None,
        source_count=1,
        trends_interest=None,
        india_relevant=False,
        previously_covered=False,
        now=datetime(2026, 1, 2, tzinfo=timezone.utc),
    )

    assert components["trends_interest"] == 0.0
    assert components["trends_available"] == 0.0
    assert components["recency"] == 0.0
    assert components["signal_coverage"] == 50.0
    assert score == pytest.approx(21.67, abs=0.02)


def test_previous_topic_is_penalized_and_input_ranges_are_validated() -> None:
    now = datetime(2026, 1, 2, tzinfo=timezone.utc)
    score, components = score_news_topic(
        published_at=now,
        source_count=1,
        trends_interest=100,
        india_relevant=True,
        previously_covered=True,
        now=now,
    )

    assert components["novelty"] == 0.0
    assert score < 100.0
    with pytest.raises(ValueError, match="between 0 and 100"):
        score_news_topic(
            published_at=now,
            source_count=1,
            trends_interest=101,
            india_relevant=False,
            previously_covered=False,
            now=now,
        )


def test_historical_score_is_ranked_only_within_imported_dataset() -> None:
    best_score, _ = score_historical_entry(rank=1, total_entries=5)
    last_score, _ = score_historical_entry(rank=5, total_entries=5)

    assert best_score == 100.0
    assert last_score == 0.0
    with pytest.raises(ValueError, match="within the imported dataset"):
        score_historical_entry(rank=6, total_entries=5)
