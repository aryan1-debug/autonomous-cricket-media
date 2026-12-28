from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum


class TopicCategory(StrEnum):
    NEWS = "news"
    STATISTICS = "statistics"
    HISTORY = "history"
    RECORDS = "records"
    IPL = "ipl"
    INTERNATIONAL = "international_cricket"
    WOMENS = "womens_cricket"
    CONTROVERSIES = "controversies"
    BUSINESS = "business"


class EvidenceKind(StrEnum):
    NEWS = "news"
    HISTORICAL = "historical"
    TRENDS = "trends"


@dataclass(frozen=True)
class RSSFeed:
    name: str
    url: str
    terms_url: str
    commercial_use_allowed: bool
    min_interval_seconds: int = 900


@dataclass(frozen=True)
class Article:
    source_name: str
    feed_url: str
    title: str
    url: str
    summary: str
    published_at: datetime | None
    published_at_raw: str
    fetched_at: datetime


@dataclass(frozen=True)
class TrendObservation:
    query: str
    period: str
    interest: int
    geography: str
    source_mode: str
    source_url: str
    imported_at: datetime


@dataclass(frozen=True)
class HistoricalMatch:
    match_id: str
    match_date: str
    match_type: str
    gender: str
    teams: tuple[str, ...]
    players: tuple[str, ...]
    venue: str
    source_archive: str
    source_url: str
    dataset_version: str


@dataclass(frozen=True)
class HistoricalInnings:
    match_id: str
    innings_number: int
    team: str
    total_runs: int
    wickets: int
    legal_balls: int


@dataclass(frozen=True)
class Opportunity:
    title: str
    category: TopicCategory
    evidence_kind: EvidenceKind
    source_urls: tuple[str, ...]
    published_at: datetime | None
    score: float
    score_components: dict[str, float] = field(default_factory=dict)
    evidence_note: str = ""
    entities: tuple[str, ...] = ()
    dedupe_key: str = ""
