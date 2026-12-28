from datetime import datetime, timezone


NEWS_SCORE_WEIGHTS = {
    "recency": 25.0,
    "corroboration": 20.0,
    "trends_interest": 25.0,
    "india_relevance": 15.0,
    "novelty": 15.0,
}


def score_news_topic(
    *,
    published_at: datetime | None,
    source_count: int,
    trends_interest: int | None,
    india_relevant: bool,
    previously_covered: bool,
    now: datetime | None = None,
) -> tuple[float, dict[str, float]]:
    if source_count < 1:
        raise ValueError("A news topic must have at least one source.")
    if trends_interest is not None and not 0 <= trends_interest <= 100:
        raise ValueError("Trends interest must be between 0 and 100.")
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    else:
        now = now.astimezone(timezone.utc)

    recency_score = 0.0
    recency_available = published_at is not None
    if published_at is not None:
        if published_at.tzinfo is None:
            published_at = published_at.replace(tzinfo=timezone.utc)
        age_hours = max(0.0, (now - published_at.astimezone(timezone.utc)).total_seconds() / 3600)
        recency_score = NEWS_SCORE_WEIGHTS["recency"] * max(
            0.0, 1.0 - age_hours / 72.0
        )

    corroboration_score = NEWS_SCORE_WEIGHTS["corroboration"] * min(
        1.0, source_count / 3.0
    )
    trends_score = (
        NEWS_SCORE_WEIGHTS["trends_interest"] * trends_interest / 100.0
        if trends_interest is not None
        else 0.0
    )
    india_score = NEWS_SCORE_WEIGHTS["india_relevance"] if india_relevant else 0.0
    novelty_score = 0.0 if previously_covered else NEWS_SCORE_WEIGHTS["novelty"]

    available_weight = (
        (NEWS_SCORE_WEIGHTS["recency"] if recency_available else 0.0)
        + NEWS_SCORE_WEIGHTS["corroboration"]
        + (NEWS_SCORE_WEIGHTS["trends_interest"] if trends_interest is not None else 0.0)
        + NEWS_SCORE_WEIGHTS["india_relevance"]
        + NEWS_SCORE_WEIGHTS["novelty"]
    )
    components = {
        "recency": round(recency_score, 2),
        "corroboration": round(corroboration_score, 2),
        "trends_interest": round(trends_score, 2),
        "india_relevance": round(india_score, 2),
        "novelty": round(novelty_score, 2),
        "signal_coverage": round(available_weight, 2),
        "source_count": float(source_count),
        "trends_available": 1.0 if trends_interest is not None else 0.0,
    }
    score = sum(
        components[name]
        for name in (
            "recency",
            "corroboration",
            "trends_interest",
            "india_relevance",
            "novelty",
        )
    )
    return round(min(100.0, max(0.0, score)), 2), components


def score_historical_entry(rank: int, total_entries: int) -> tuple[float, dict[str, float]]:
    if total_entries < 1 or not 1 <= rank <= total_entries:
        raise ValueError("Historical rank must be within the imported dataset.")
    score = (
        100.0
        if total_entries == 1
        else 100.0 * (total_entries - rank) / (total_entries - 1)
    )
    return round(score, 2), {
        "archive_rank_percentile": round(score, 2),
        "rank_in_imported_dataset": float(rank),
        "imported_dataset_size": float(total_entries),
    }
