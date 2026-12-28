import json
from datetime import date, datetime, timedelta, timezone
from typing import Any

from cricket_media.research.deduplication import dedupe_key, normalize_title
from cricket_media.research.models import (
    EvidenceKind,
    Opportunity,
    TopicCategory,
)
from cricket_media.research.scoring import (
    score_historical_entry,
    score_news_topic,
)
from cricket_media.research.storage import ResearchStore

INDIA_RELEVANCE_ENTITIES = {"India", "IPL", "T20 World Cup"}


def build_daily_opportunities(
    store: ResearchStore,
    report_date: date,
    *,
    now: datetime | None = None,
    limit: int = 20,
) -> tuple[Opportunity, ...]:
    if not 1 <= limit <= 20:
        raise ValueError("Opportunity limit must be between 1 and 20.")
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    else:
        now = now.astimezone(timezone.utc)

    news = _news_opportunities(store, report_date, now)
    historical = _historical_opportunities(store, report_date)
    combined = sorted(
        (*news, *historical),
        key=lambda item: (-item.score, item.title.casefold(), item.evidence_kind.value),
    )[:limit]
    store.clear_opportunities_for_date(report_date.isoformat())
    for opportunity in combined:
        store.save_opportunity(
            report_date.isoformat(),
            opportunity,
            opportunity.dedupe_key or dedupe_key(opportunity.title),
        )
    return tuple(combined)


def _news_opportunities(
    store: ResearchStore, report_date: date, now: datetime
) -> list[Opportunity]:
    articles = store.articles_for_research(now - timedelta(days=7))
    if not articles:
        return []
    trend_rows = store.trend_observations()
    groups: dict[str, list[Any]] = {}
    article_by_id = {int(row["article_id"]): row for row in articles}

    for row in articles:
        root_id = _duplicate_root(int(row["article_id"]), article_by_id)
        groups.setdefault(f"article:{root_id}", []).append(row)

    opportunities = []
    previous_date = report_date - timedelta(days=30)
    for group in groups.values():
        published_rows = [
            row for row in group if row["published_at"] is not None
        ]
        latest = max(
            published_rows or group,
            key=lambda row: row["published_at"] or row["fetched_at"],
        )
        title = latest["title"]
        source_urls = tuple(
            sorted({row["source_url"] for row in group}, key=str.casefold)
        )
        source_names = {row["source_name"] for row in group}
        entities = tuple(
            sorted(
                {
                    entity
                    for row in group
                    for entity in json.loads(row["entities_json"])
                },
                key=str.casefold,
            )
        )
        group_key = dedupe_key(title)
        trend_text = " ".join(
            [title, *(row["summary"] for row in group if row["summary"])]
        )
        interest, trend_source = _matching_trend(
            trend_text, trend_rows, report_date
        )
        score, components = score_news_topic(
            published_at=_parse_datetime(latest["published_at"]),
            source_count=len(source_names),
            trends_interest=interest,
            india_relevant=bool(INDIA_RELEVANCE_ENTITIES.intersection(entities)),
            previously_covered=store.topic_seen_since(
                group_key, previous_date.isoformat(), report_date.isoformat()
            ),
            now=now,
        )
        all_sources = source_urls + ((trend_source,) if trend_source else ())
        trend_note = (
            f"Manual Google Trends export signal: {interest}/100."
            if interest is not None
            else "No supported Google Trends signal is available for this topic."
        )
        note = (
            f"Lead based on RSS metadata from {len(source_names)} source(s); "
            f"{trend_note} This is not a fact-check."
        )
        opportunities.append(
            Opportunity(
                title=title,
                category=TopicCategory(latest["category"]),
                evidence_kind=EvidenceKind.NEWS,
                source_urls=all_sources,
                published_at=_parse_datetime(latest["published_at"]),
                score=score,
                score_components=components,
                evidence_note=note,
                entities=entities,
                dedupe_key=group_key,
            )
        )
    return opportunities


def _historical_opportunities(
    store: ResearchStore, report_date: date
) -> list[Opportunity]:
    rows = store.historical_opportunity_candidates(limit=200)
    if not rows:
        return []
    total = len(rows)
    opportunities = []
    for rank, row in enumerate(rows, start=1):
        teams = json.loads(row["teams_json"])
        opponents = [team for team in teams if team != row["team"]]
        opponent_text = opponents[0] if opponents else "opponent not recorded"
        title = (
            f"Historical {row['match_type']} innings: {row['team']} scored "
            f"{row['total_runs']} against {opponent_text}"
        )
        key = f"cricsheet:{row['match_id']}:{row['innings_number']}"
        key_hash = dedupe_key(key)
        if store.topic_seen_since(
            key_hash,
            (report_date - timedelta(days=30)).isoformat(),
            report_date.isoformat(),
        ):
            continue
        score, components = score_historical_entry(rank, total)
        components["wickets_lost"] = float(row["wickets"])
        components["legal_balls"] = float(row["legal_balls"])
        note = (
            f"Historical Cricsheet data only: match date {row['match_date']}; "
            f"dataset version {row['dataset_version']}; archive {row['source_archive']}. "
            f"Rank is within the {total} highest-scoring innings returned by this "
            "import scan, not a verified all-time world record. Not live match data."
        )
        opportunities.append(
            Opportunity(
                title=title,
                category=TopicCategory.STATISTICS,
                evidence_kind=EvidenceKind.HISTORICAL,
                source_urls=(row["source_url"],),
                published_at=None,
                score=score,
                score_components=components,
                evidence_note=note,
                entities=tuple(teams),
                dedupe_key=key_hash,
            )
        )
    return opportunities


def _duplicate_root(article_id: int, article_by_id: dict[int, Any]) -> int:
    current = article_id
    seen = {current}
    while current in article_by_id:
        duplicate_of = article_by_id[current]["duplicate_of"]
        if duplicate_of is None:
            break
        duplicate_id = int(duplicate_of)
        if duplicate_id in seen:
            break
        seen.add(duplicate_id)
        current = duplicate_id
    return current


def _matching_trend(
    text: str, rows: list[Any], report_date: date
) -> tuple[int | None, str | None]:
    title_tokens = set(normalize_title(text).split())
    earliest_period = (report_date - timedelta(days=30)).isoformat()
    latest_period = report_date.isoformat()
    matches = []
    for row in rows:
        query_tokens = set(normalize_title(row["query"]).split())
        if (
            row["geography"].casefold() == "in"
            and earliest_period <= row["period"] <= latest_period
            and query_tokens
            and query_tokens.issubset(title_tokens)
        ):
            matches.append(row)
    if not matches:
        return None, None
    selected = max(matches, key=lambda row: (row["period"], len(row["query"])))
    return int(selected["interest"]), selected["source_url"]


def _parse_datetime(value: str | None) -> datetime | None:
    if value is None:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


