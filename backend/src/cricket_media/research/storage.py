import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from cricket_media.research.deduplication import canonicalize_url, normalize_title
from cricket_media.research.models import (
    Article,
    HistoricalInnings,
    HistoricalMatch,
    Opportunity,
    RSSFeed,
    TrendObservation,
)


SCHEMA_VERSION = 1


class ResearchStore:
    def __init__(self, database_path: str | Path):
        self.database_path = str(database_path)
        if self.database_path != ":memory:":
            Path(self.database_path).parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(self.database_path)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._initialize()

    def close(self) -> None:
        self._connection.close()

    def commit(self) -> None:
        self._connection.commit()

    def __enter__(self) -> "ResearchStore":
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        self.close()

    def _initialize(self) -> None:
        self._connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS schema_info (
                version INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sources (
                source_key TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                kind TEXT NOT NULL,
                source_url TEXT NOT NULL,
                terms_url TEXT NOT NULL,
                commercial_use_allowed INTEGER NOT NULL CHECK (commercial_use_allowed IN (0, 1)),
                last_fetched_at TEXT,
                poll_interval_seconds INTEGER NOT NULL DEFAULT 900,
                etag TEXT,
                last_modified TEXT
            );
            CREATE TABLE IF NOT EXISTS articles (
                article_id INTEGER PRIMARY KEY,
                source_key TEXT NOT NULL REFERENCES sources(source_key),
                canonical_url TEXT NOT NULL,
                source_url TEXT NOT NULL,
                title TEXT NOT NULL,
                summary TEXT NOT NULL,
                published_at TEXT,
                published_at_raw TEXT NOT NULL,
                fetched_at TEXT NOT NULL,
                normalized_title TEXT NOT NULL,
                category TEXT NOT NULL,
                entities_json TEXT NOT NULL,
                duplicate_of INTEGER REFERENCES articles(article_id),
                UNIQUE (source_key, canonical_url)
            );
            CREATE INDEX IF NOT EXISTS idx_articles_published_at ON articles(published_at);
            CREATE INDEX IF NOT EXISTS idx_articles_normalized_title ON articles(normalized_title);
            CREATE TABLE IF NOT EXISTS trend_observations (
                observation_id INTEGER PRIMARY KEY,
                query TEXT NOT NULL,
                period TEXT NOT NULL,
                interest INTEGER NOT NULL CHECK (interest BETWEEN 0 AND 100),
                geography TEXT NOT NULL,
                source_mode TEXT NOT NULL,
                source_url TEXT NOT NULL,
                imported_at TEXT NOT NULL,
                UNIQUE (query, period, geography, source_mode)
            );
            CREATE TABLE IF NOT EXISTS historical_matches (
                match_id TEXT PRIMARY KEY,
                match_date TEXT NOT NULL,
                match_type TEXT NOT NULL,
                gender TEXT NOT NULL,
                teams_json TEXT NOT NULL,
                players_json TEXT NOT NULL,
                venue TEXT NOT NULL,
                source_archive TEXT NOT NULL,
                source_url TEXT NOT NULL,
                dataset_version TEXT NOT NULL,
                evidence_kind TEXT NOT NULL DEFAULT 'historical'
            );
            CREATE TABLE IF NOT EXISTS historical_innings (
                match_id TEXT NOT NULL REFERENCES historical_matches(match_id) ON DELETE CASCADE,
                innings_number INTEGER NOT NULL,
                team TEXT NOT NULL,
                total_runs INTEGER NOT NULL,
                wickets INTEGER NOT NULL,
                legal_balls INTEGER NOT NULL,
                PRIMARY KEY (match_id, innings_number)
            );
            CREATE TABLE IF NOT EXISTS opportunities (
                opportunity_id INTEGER PRIMARY KEY,
                report_date TEXT NOT NULL,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                evidence_kind TEXT NOT NULL,
                entities_json TEXT NOT NULL,
                source_urls_json TEXT NOT NULL,
                published_at TEXT,
                score REAL NOT NULL CHECK (score BETWEEN 0 AND 100),
                score_components_json TEXT NOT NULL,
                evidence_note TEXT NOT NULL,
                dedupe_key TEXT NOT NULL,
                UNIQUE (report_date, dedupe_key)
            );
            CREATE INDEX IF NOT EXISTS idx_opportunities_report_score
                ON opportunities(report_date, score DESC);
            """
        )
        current = self._connection.execute(
            "SELECT version FROM schema_info LIMIT 1"
        ).fetchone()
        if current is None:
            self._connection.execute(
                "INSERT INTO schema_info (version) VALUES (?)", (SCHEMA_VERSION,)
            )
        elif current["version"] != SCHEMA_VERSION:
            raise RuntimeError(
                f"Unsupported research database schema version: {current['version']}"
            )
        self._connection.commit()

    def upsert_feed(self, feed: RSSFeed) -> str:
        source_key = f"rss:{feed.url}"
        self._connection.execute(
            """
            INSERT INTO sources
                (source_key, name, kind, source_url, terms_url, commercial_use_allowed,
                 poll_interval_seconds)
            VALUES (?, ?, 'rss', ?, ?, ?, ?)
            ON CONFLICT(source_key) DO UPDATE SET
                name = excluded.name,
                terms_url = excluded.terms_url,
                commercial_use_allowed = excluded.commercial_use_allowed,
                poll_interval_seconds = MAX(
                    sources.poll_interval_seconds, excluded.poll_interval_seconds
                )
            """,
            (
                source_key,
                feed.name,
                feed.url,
                feed.terms_url,
                int(feed.commercial_use_allowed),
                max(900, feed.min_interval_seconds),
            ),
        )
        self._connection.commit()
        return source_key

    def update_feed_fetch_state(
        self,
        source_key: str,
        fetched_at: datetime,
        etag: str | None,
        last_modified: str | None,
        poll_interval_seconds: int,
    ) -> None:
        self._connection.execute(
            """
            UPDATE sources
            SET last_fetched_at = ?, etag = ?, last_modified = ?,
                poll_interval_seconds = ?
            WHERE source_key = ?
            """,
            (
                _datetime_text(fetched_at),
                etag,
                last_modified,
                max(900, poll_interval_seconds),
                source_key,
            ),
        )
        self._connection.commit()

    def feed_fetch_state(self, source_key: str) -> sqlite3.Row | None:
        return self._connection.execute(
            """
            SELECT last_fetched_at, poll_interval_seconds, etag, last_modified
            FROM sources WHERE source_key = ?
            """,
            (source_key,),
        ).fetchone()

    def save_article(
        self,
        source_key: str,
        article: Article,
        category: str,
        entities: tuple[str, ...],
        duplicate_of: int | None = None,
    ) -> int:
        cursor = self._connection.execute(
            """
            INSERT INTO articles (
                source_key, canonical_url, source_url, title, summary, published_at,
                published_at_raw, fetched_at, normalized_title, category,
                entities_json, duplicate_of
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(source_key, canonical_url) DO UPDATE SET
                source_url = excluded.source_url,
                title = excluded.title,
                summary = excluded.summary,
                published_at = excluded.published_at,
                published_at_raw = excluded.published_at_raw,
                fetched_at = excluded.fetched_at,
                normalized_title = excluded.normalized_title,
                category = excluded.category,
                entities_json = excluded.entities_json,
                duplicate_of = COALESCE(articles.duplicate_of, excluded.duplicate_of)
            RETURNING article_id
            """,
            (
                source_key,
                canonicalize_url(article.url),
                article.url,
                article.title,
                article.summary,
                _datetime_text(article.published_at),
                article.published_at_raw,
                _datetime_text(article.fetched_at),
                normalize_title(article.title),
                category,
                json.dumps(entities, ensure_ascii=False),
                duplicate_of,
            ),
        )
        row = cursor.fetchone()
        if row is None:
            raise RuntimeError("SQLite did not return the saved article id.")
        self._connection.commit()
        return int(row["article_id"])

    def find_duplicate_article(
        self,
        normalized_title: str,
        published_at: datetime | None,
        threshold: float = 0.85,
        exclude_url: str | None = None,
    ) -> int | None:
        from cricket_media.research.deduplication import title_similarity

        normalized_title = normalize_title(normalized_title)
        if len(normalized_title.split()) < 3:
            return None
        canonical_exclude_url = (
            canonicalize_url(exclude_url) if exclude_url is not None else None
        )
        candidates = self._connection.execute(
            """
            SELECT article_id, normalized_title, published_at, canonical_url
            FROM articles
            ORDER BY article_id DESC
            LIMIT 2000
            """
        ).fetchall()
        for candidate in candidates:
            if candidate["canonical_url"] == canonical_exclude_url:
                continue
            candidate_date = _parse_datetime(candidate["published_at"])
            if not _within_72_hours(published_at, candidate_date):
                continue
            if title_similarity(normalized_title, candidate["normalized_title"]) >= threshold:
                return int(candidate["article_id"])
        return None

    def save_trend_observation(self, observation: TrendObservation) -> None:
        self._connection.execute(
            """
            INSERT INTO trend_observations (
                query, period, interest, geography, source_mode, source_url, imported_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(query, period, geography, source_mode) DO UPDATE SET
                interest = excluded.interest,
                source_url = excluded.source_url,
                imported_at = excluded.imported_at
            """,
            (
                observation.query,
                observation.period,
                observation.interest,
                observation.geography,
                observation.source_mode,
                observation.source_url,
                _datetime_text(observation.imported_at),
            ),
        )
        self._connection.commit()

    def save_historical_match(
        self,
        match: HistoricalMatch,
        innings: tuple[HistoricalInnings, ...],
        *,
        commit: bool = True,
    ) -> None:
        self._connection.execute(
            """
            INSERT INTO historical_matches (
                match_id, match_date, match_type, gender, teams_json, players_json,
                venue, source_archive, source_url, dataset_version
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(match_id) DO UPDATE SET
                match_date = excluded.match_date,
                match_type = excluded.match_type,
                gender = excluded.gender,
                teams_json = excluded.teams_json,
                players_json = excluded.players_json,
                venue = excluded.venue,
                source_archive = excluded.source_archive,
                source_url = excluded.source_url,
                dataset_version = excluded.dataset_version
            """,
            (
                match.match_id,
                match.match_date,
                match.match_type,
                match.gender,
                json.dumps(match.teams, ensure_ascii=False),
                json.dumps(match.players, ensure_ascii=False),
                match.venue,
                match.source_archive,
                match.source_url,
                match.dataset_version,
            ),
        )
        for innings_item in innings:
            self._connection.execute(
                """
                INSERT INTO historical_innings (
                    match_id, innings_number, team, total_runs, wickets, legal_balls
                )
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(match_id, innings_number) DO UPDATE SET
                    team = excluded.team,
                    total_runs = excluded.total_runs,
                    wickets = excluded.wickets,
                    legal_balls = excluded.legal_balls
                """,
                (
                    innings_item.match_id,
                    innings_item.innings_number,
                    innings_item.team,
                    innings_item.total_runs,
                    innings_item.wickets,
                    innings_item.legal_balls,
                ),
            )
        if commit:
            self._connection.commit()

    def save_opportunity(
        self,
        report_date: str,
        opportunity: Opportunity,
        dedupe_key: str,
    ) -> None:
        self._connection.execute(
            """
            INSERT INTO opportunities (
                report_date, title, category, evidence_kind, entities_json,
                source_urls_json, published_at, score, score_components_json,
                evidence_note, dedupe_key
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(report_date, dedupe_key) DO UPDATE SET
                title = excluded.title,
                category = excluded.category,
                evidence_kind = excluded.evidence_kind,
                entities_json = excluded.entities_json,
                source_urls_json = excluded.source_urls_json,
                published_at = excluded.published_at,
                score = excluded.score,
                score_components_json = excluded.score_components_json,
                evidence_note = excluded.evidence_note
            """,
            (
                report_date,
                opportunity.title,
                opportunity.category.value,
                opportunity.evidence_kind.value,
                json.dumps(opportunity.entities, ensure_ascii=False),
                json.dumps(opportunity.source_urls, ensure_ascii=False),
                _datetime_text(opportunity.published_at),
                opportunity.score,
                json.dumps(opportunity.score_components, ensure_ascii=False, sort_keys=True),
                opportunity.evidence_note,
                dedupe_key,
            ),
        )
        self._connection.commit()

    def opportunities_for_date(self, report_date: str, limit: int = 20) -> list[sqlite3.Row]:
        if not 1 <= limit <= 20:
            raise ValueError("Report limit must be between 1 and 20.")
        return self._connection.execute(
            """
            SELECT title, category, evidence_kind, entities_json, source_urls_json,
                   published_at, score, score_components_json, evidence_note
            FROM opportunities
            WHERE report_date = ?
            ORDER BY score DESC, title COLLATE NOCASE
            LIMIT ?
            """,
            (report_date, limit),
        ).fetchall()

    def article_count(self) -> int:
        row = self._connection.execute("SELECT COUNT(*) AS count FROM articles").fetchone()
        return int(row["count"])

    def article_by_id(self, article_id: int) -> sqlite3.Row | None:
        return self._connection.execute(
            "SELECT * FROM articles WHERE article_id = ?", (article_id,)
        ).fetchone()

    def historical_match_count(self) -> int:
        row = self._connection.execute(
            "SELECT COUNT(*) AS count FROM historical_matches"
        ).fetchone()
        return int(row["count"])

    def historical_innings_for_match(self, match_id: str) -> list[sqlite3.Row]:
        return self._connection.execute(
            """
            SELECT innings_number, team, total_runs, wickets, legal_balls
            FROM historical_innings WHERE match_id = ?
            ORDER BY innings_number
            """,
            (match_id,),
        ).fetchall()

    def articles_for_research(
        self, since: datetime, limit: int = 5_000
    ) -> list[sqlite3.Row]:
        if not 1 <= limit <= 5_000:
            raise ValueError("Article query limit must be between 1 and 5000.")
        return self._connection.execute(
            """
            SELECT a.article_id, a.title, a.summary, a.source_url, a.published_at,
                   a.published_at_raw, a.fetched_at, a.category, a.entities_json,
                   a.duplicate_of, s.name AS source_name
            FROM articles AS a
            JOIN sources AS s ON s.source_key = a.source_key
            WHERE COALESCE(a.published_at, a.fetched_at) >= ?
            ORDER BY COALESCE(a.published_at, a.fetched_at) DESC
            LIMIT ?
            """,
            (_datetime_text(since), limit),
        ).fetchall()

    def trend_observations(self, limit: int = 5_000) -> list[sqlite3.Row]:
        if not 1 <= limit <= 5_000:
            raise ValueError("Trend query limit must be between 1 and 5000.")
        return self._connection.execute(
            """
            SELECT query, period, interest, geography, source_mode, source_url
            FROM trend_observations
            ORDER BY period DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    def historical_opportunity_candidates(self, limit: int = 200) -> list[sqlite3.Row]:
        if not 1 <= limit <= 1_000:
            raise ValueError("Historical candidate limit must be between 1 and 1000.")
        return self._connection.execute(
            """
            SELECT h.match_id, h.match_date, h.match_type, h.gender, h.teams_json,
                   h.source_url, h.source_archive, h.dataset_version,
                   i.innings_number, i.team, i.total_runs, i.wickets, i.legal_balls
            FROM historical_innings AS i
            JOIN historical_matches AS h ON h.match_id = i.match_id
            ORDER BY i.total_runs DESC, h.match_date DESC, h.match_id
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    def historical_innings_count(self) -> int:
        row = self._connection.execute(
            "SELECT COUNT(*) AS count FROM historical_innings"
        ).fetchone()
        return int(row["count"])

    def known_historical_entities(self) -> tuple[str, ...]:
        rows = self._connection.execute(
            "SELECT teams_json, players_json FROM historical_matches"
        ).fetchall()
        names: set[str] = set()
        for row in rows:
            for serialized in (row["teams_json"], row["players_json"]):
                values = json.loads(serialized)
                names.update(value for value in values if isinstance(value, str))
        return tuple(sorted(names, key=str.casefold))

    def topic_seen_since(
        self, dedupe_key: str, since_date: str, before_date: str
    ) -> bool:
        return self._connection.execute(
            """
            SELECT 1 FROM opportunities
            WHERE dedupe_key = ? AND report_date >= ? AND report_date < ?
            LIMIT 1
            """,
            (dedupe_key, since_date, before_date),
        ).fetchone() is not None

    def clear_opportunities_for_date(self, report_date: str) -> None:
        self._connection.execute(
            "DELETE FROM opportunities WHERE report_date = ?", (report_date,)
        )
        self._connection.commit()


def _datetime_text(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


def _parse_datetime(value: str | None) -> datetime | None:
    if value is None:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _within_72_hours(left: datetime | None, right: datetime | None) -> bool:
    if left is None or right is None:
        return False
    if left.tzinfo is None:
        left = left.replace(tzinfo=timezone.utc)
    if right.tzinfo is None:
        right = right.replace(tzinfo=timezone.utc)
    return abs((left - right).total_seconds()) <= 72 * 60 * 60

