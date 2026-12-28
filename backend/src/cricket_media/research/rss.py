import json
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

from cricket_media.research.deduplication import normalize_title
from cricket_media.research.entities import (
    classify_topic,
    extract_entities,
    is_cricket_related,
)
from cricket_media.research.models import Article, RSSFeed
from cricket_media.research.storage import ResearchStore

MAX_FEED_BYTES = 2 * 1024 * 1024
MAX_SUMMARY_CHARACTERS = 4_000
MIN_POLL_INTERVAL_SECONDS = 900
MAX_FEED_ATTEMPTS = 3
RETRY_DELAYS_SECONDS = (1, 2)
RETRYABLE_HTTP_STATUS_CODES = frozenset({500, 502, 503, 504})
USER_AGENT = "CricketResearchEngine/0.1 (+RSS metadata; contact configured by operator)"


class FeedConfigurationError(ValueError):
    pass


class FeedTermsError(PermissionError):
    pass


class FeedRateLimitError(RuntimeError):
    def __init__(self, retry_after_seconds: int):
        self.retry_after_seconds = retry_after_seconds
        super().__init__(
            f"RSS source requested a pause of {retry_after_seconds} seconds."
        )


@dataclass(frozen=True)
class ParsedFeed:
    articles: tuple[Article, ...]
    ttl_seconds: int | None
    title: str


@dataclass(frozen=True)
class CollectionResult:
    fetched_count: int
    stored_count: int
    not_modified: bool
    next_poll_seconds: int


def parse_feed_configuration(raw: str) -> tuple[RSSFeed, ...]:
    if not raw.strip():
        return ()
    try:
        values = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise FeedConfigurationError(
            "CRICKET_RSS_FEEDS must contain a JSON array."
        ) from exc
    if not isinstance(values, list):
        raise FeedConfigurationError("CRICKET_RSS_FEEDS must be a JSON array.")

    feeds = []
    seen_urls: set[str] = set()
    for index, value in enumerate(values):
        if not isinstance(value, dict):
            raise FeedConfigurationError(f"Feed entry {index + 1} must be an object.")
        name = str(value.get("name", "")).strip()
        url = str(value.get("url", "")).strip()
        terms_url = str(value.get("terms_url", "")).strip()
        allowed = value.get("commercial_use_allowed", False)
        if not name or not url or not terms_url:
            raise FeedConfigurationError(
                f"Feed entry {index + 1} needs name, url, and terms_url."
            )
        if allowed is not True:
            raise FeedTermsError(
                f"Feed {name!r} is disabled until commercial-use permission is confirmed."
            )
        _validate_https_url(url, "feed URL")
        _validate_https_url(terms_url, "terms URL")
        if url in seen_urls:
            continue
        seen_urls.add(url)
        interval = value.get("min_interval_seconds", MIN_POLL_INTERVAL_SECONDS)
        if not isinstance(interval, int) or isinstance(interval, bool) or interval < 0:
            raise FeedConfigurationError(
                f"Feed {name!r} min_interval_seconds must be a non-negative integer."
            )
        feeds.append(
            RSSFeed(
                name=name,
                url=url,
                terms_url=terms_url,
                commercial_use_allowed=True,
                min_interval_seconds=max(MIN_POLL_INTERVAL_SECONDS, interval),
            )
        )
    return tuple(feeds)


def parse_feed(
    payload: bytes,
    feed: RSSFeed,
    fetched_at: datetime | None = None,
) -> ParsedFeed:
    if len(payload) > MAX_FEED_BYTES:
        raise ValueError(f"RSS response exceeds {MAX_FEED_BYTES} bytes.")
    if b"<!DOCTYPE" in payload.upper() or b"<!ENTITY" in payload.upper():
        raise ValueError("RSS document types and entity declarations are not accepted.")
    fetched_at = fetched_at or datetime.now(timezone.utc)
    root = ET.fromstring(payload)

    channel = next(
        (node for node in root.iter() if _local_name(node.tag) == "channel"),
        root,
    )
    feed_title = _child_text(channel, "title") or feed.name
    ttl_raw = _child_text(channel, "ttl")
    ttl_minutes = _positive_int(ttl_raw)
    ttl_seconds = ttl_minutes * 60 if ttl_minutes is not None else None
    if ttl_seconds is not None:
        ttl_seconds = max(MIN_POLL_INTERVAL_SECONDS, ttl_seconds)

    articles = []
    for node in root.iter():
        if _local_name(node.tag) not in {"item", "entry"}:
            continue
        title = _child_text(node, "title")
        link = _item_link(node)
        if not title or not link:
            continue
        _validate_https_url(link, "article URL")
        raw_date = (
            _child_text(node, "pubDate")
            or _child_text(node, "published")
            or _child_text(node, "updated")
            or _child_text(node, "date")
            or ""
        )
        articles.append(
            Article(
                source_name=feed.name,
                feed_url=feed.url,
                title=title[:1_000],
                url=link,
                summary=(_child_text(node, "description") or _child_text(node, "summary") or "")[
                    :MAX_SUMMARY_CHARACTERS
                ],
                published_at=parse_publication_date(raw_date),
                published_at_raw=raw_date,
                fetched_at=fetched_at,
            )
        )
    return ParsedFeed(tuple(articles), ttl_seconds, feed_title)


def parse_publication_date(value: str) -> datetime | None:
    if not value:
        return None
    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError, OverflowError):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def collect_feed(
    feed: RSSFeed,
    store: ResearchStore,
    *,
    now: datetime | None = None,
    timeout_seconds: int = 15,
) -> CollectionResult:
    _ensure_feed_is_permitted(feed)
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    else:
        now = now.astimezone(timezone.utc)
    source_key = store.upsert_feed(feed)
    state = store.feed_fetch_state(source_key)
    interval = max(MIN_POLL_INTERVAL_SECONDS, feed.min_interval_seconds)
    if state is not None:
        interval = max(interval, int(state["poll_interval_seconds"]))
        last_fetched = _parse_stored_datetime(state["last_fetched_at"])
        if last_fetched is not None:
            remaining = interval - int((now - last_fetched).total_seconds())
            if remaining > 0:
                raise FeedRateLimitError(remaining)

    headers = {"User-Agent": USER_AGENT, "Accept": "application/rss+xml, application/atom+xml, application/xml"}
    if state is not None:
        if state["etag"]:
            headers["If-None-Match"] = state["etag"]
        if state["last_modified"]:
            headers["If-Modified-Since"] = state["last_modified"]
    request = urllib.request.Request(feed.url, headers=headers)

    try:
        response = _open_feed(request, timeout_seconds)
    except urllib.error.HTTPError as exc:
        if exc.code == 304:
            store.update_feed_fetch_state(
                source_key,
                now,
                state["etag"] if state else None,
                state["last_modified"] if state else None,
                interval,
            )
            return CollectionResult(0, 0, True, interval)
        if exc.code == 429:
            retry_after = _retry_after_seconds(exc.headers.get("Retry-After"), now)
            store.update_feed_fetch_state(
                source_key,
                now,
                state["etag"] if state else None,
                state["last_modified"] if state else None,
                max(interval, retry_after),
            )
            raise FeedRateLimitError(max(interval, retry_after)) from exc
        raise

    with response:
        payload = response.read(MAX_FEED_BYTES + 1)
        if len(payload) > MAX_FEED_BYTES:
            raise ValueError(f"RSS response exceeds {MAX_FEED_BYTES} bytes.")
        etag = response.headers.get("ETag")
        last_modified = response.headers.get("Last-Modified")
    parsed = parse_feed(payload, feed, now)
    next_interval = max(
        interval,
        parsed.ttl_seconds or MIN_POLL_INTERVAL_SECONDS,
    )
    stored_count = 0
    known_entities = store.known_historical_entities()
    for article in parsed.articles:
        article_text = f"{article.title} {article.summary}"
        if not is_cricket_related(article_text, known_entities):
            continue
        normalized = normalize_title(article.title)
        duplicate_id = store.find_duplicate_article(
            normalized,
            article.published_at,
            exclude_url=article.url,
        )
        category = classify_topic(article_text).value
        entities = extract_entities(article_text, known_entities=known_entities)
        store.save_article(
            source_key,
            article,
            category,
            entities,
            duplicate_of=duplicate_id,
        )
        stored_count += 1
    store.update_feed_fetch_state(
        source_key,
        now,
        etag,
        last_modified,
        next_interval,
    )
    return CollectionResult(len(parsed.articles), stored_count, False, next_interval)


def _open_feed(request: urllib.request.Request, timeout_seconds: int):
    for attempt in range(1, MAX_FEED_ATTEMPTS + 1):
        try:
            return urllib.request.urlopen(request, timeout=timeout_seconds)
        except urllib.error.HTTPError as exc:
            if (
                exc.code not in RETRYABLE_HTTP_STATUS_CODES
                or attempt == MAX_FEED_ATTEMPTS
            ):
                raise
            exc.close()
        except (urllib.error.URLError, TimeoutError):
            if attempt == MAX_FEED_ATTEMPTS:
                raise
        time.sleep(RETRY_DELAYS_SECONDS[attempt - 1])
    raise RuntimeError("RSS retry loop exited unexpectedly.")


def _ensure_feed_is_permitted(feed: RSSFeed) -> None:
    _validate_https_url(feed.url, "feed URL")
    _validate_https_url(feed.terms_url, "terms URL")
    if not feed.commercial_use_allowed:
        raise FeedTermsError(
            f"Feed {feed.name!r} is disabled until its terms permit commercial use."
        )
    if feed.min_interval_seconds < MIN_POLL_INTERVAL_SECONDS:
        raise FeedConfigurationError(
            f"Feed {feed.name!r} poll interval cannot be less than 15 minutes."
        )


def _validate_https_url(value: str, label: str) -> None:
    parsed = urllib.parse.urlsplit(value)
    if parsed.scheme.casefold() != "https" or not parsed.hostname:
        raise FeedConfigurationError(f"{label} must be an absolute HTTPS URL.")
    try:
        port = parsed.port
    except ValueError as exc:
        raise FeedConfigurationError(f"{label} has an invalid port.") from exc
    if port not in (None, 443):
        raise FeedConfigurationError(f"{label} must use the standard HTTPS port.")
    if parsed.username or parsed.password:
        raise FeedConfigurationError(f"{label} must not contain credentials.")


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].casefold()


def _child_text(parent: ET.Element, name: str) -> str | None:
    for child in list(parent):
        if _local_name(child.tag) == name.casefold():
            return " ".join("".join(child.itertext()).split())
    return None


def _item_link(node: ET.Element) -> str | None:
    for child in list(node):
        if _local_name(child.tag) != "link":
            continue
        href = child.attrib.get("href")
        candidate = href or child.text
        if candidate and candidate.strip():
            return candidate.strip()
    return None


def _positive_int(value: str | None) -> int | None:
    if value is None:
        return None
    try:
        parsed = int(value)
    except ValueError:
        return None
    return parsed if parsed > 0 else None


def _parse_stored_datetime(value: str | None) -> datetime | None:
    if value is None:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _retry_after_seconds(value: str | None, now: datetime) -> int:
    if value is None:
        return MIN_POLL_INTERVAL_SECONDS
    try:
        return max(MIN_POLL_INTERVAL_SECONDS, int(value))
    except ValueError:
        try:
            retry_at = parsedate_to_datetime(value)
        except (TypeError, ValueError, OverflowError):
            return MIN_POLL_INTERVAL_SECONDS
        if retry_at.tzinfo is None:
            retry_at = retry_at.replace(tzinfo=timezone.utc)
        return max(
            MIN_POLL_INTERVAL_SECONDS,
            int((retry_at.astimezone(timezone.utc) - now).total_seconds()),
        )
