import io
import urllib.error
from datetime import datetime, timedelta, timezone

import pytest

from cricket_media.research.models import RSSFeed
from cricket_media.research.rss import (
    FeedRateLimitError,
    FeedTermsError,
    collect_feed,
    parse_feed,
    parse_feed_configuration,
)
from cricket_media.research.storage import ResearchStore


RSS_XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>TEST FIXTURE Cricket Feed</title>
    <ttl>15</ttl>
    <item>
      <title>TEST FIXTURE: India announce cricket squad</title>
      <description>Synthetic summary; not a real story.</description>
      <link>https://example.test/story/one?utm_source=fixture</link>
      <pubDate>Fri, 02 Jan 2026 03:04:00 GMT</pubDate>
    </item>
  </channel>
</rss>"""

NON_CRICKET_XML = b"""<rss version="2.0">
  <channel><title>TEST FIXTURE General Feed</title>
    <item>
      <title>TEST FIXTURE: India opens new transport route</title>
      <description>Synthetic unrelated news item.</description>
      <link>https://example.test/transport</link>
      <pubDate>Fri, 02 Jan 2026 03:04:00 GMT</pubDate>
    </item>
  </channel>
</rss>"""


class FakeResponse(io.BytesIO):
    headers = {"ETag": '"test-etag"', "Last-Modified": "Fri, 02 Jan 2026 03:04:00 GMT"}

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()


def allowed_feed() -> RSSFeed:
    return RSSFeed(
        name="Synthetic permitted test feed",
        url="https://example.test/feed.xml",
        terms_url="https://example.test/terms",
        commercial_use_allowed=True,
    )


def test_rss_parser_preserves_original_url_and_publication_timestamp() -> None:
    fetched_at = datetime(2026, 1, 2, 4, tzinfo=timezone.utc)

    parsed = parse_feed(RSS_XML, allowed_feed(), fetched_at)

    assert parsed.title == "TEST FIXTURE Cricket Feed"
    assert parsed.ttl_seconds == 900
    assert len(parsed.articles) == 1
    article = parsed.articles[0]
    assert article.url == "https://example.test/story/one?utm_source=fixture"
    assert article.published_at == datetime(2026, 1, 2, 3, 4, tzinfo=timezone.utc)
    assert article.published_at_raw == "Fri, 02 Jan 2026 03:04:00 GMT"


def test_rss_parser_accepts_atom_and_leaves_missing_date_unset() -> None:
    atom_xml = b"""<feed xmlns="http://www.w3.org/2005/Atom">
      <title>TEST FIXTURE Atom feed</title>
      <entry>
        <title>TEST FIXTURE: India cricket history</title>
        <link href="https://example.test/atom-story"/>
        <summary>Synthetic Atom fixture.</summary>
      </entry>
    </feed>"""

    parsed = parse_feed(atom_xml, allowed_feed())

    assert len(parsed.articles) == 1
    assert parsed.articles[0].published_at is None
    assert parsed.articles[0].published_at_raw == ""


def test_rss_parser_rejects_doctype_and_oversized_documents() -> None:
    with pytest.raises(ValueError, match="entity declarations"):
        parse_feed(b"<!DOCTYPE rss><rss/>", allowed_feed())

    with pytest.raises(ValueError, match="exceeds"):
        parse_feed(b"x" * (2 * 1024 * 1024 + 1), allowed_feed())


def test_feed_configuration_requires_confirmed_commercial_permission() -> None:
    raw = (
        '[{"name":"BBC","url":"https://example.test/feed",'
        '"terms_url":"https://example.test/terms",'
        '"commercial_use_allowed":false}]'
    )

    with pytest.raises(FeedTermsError, match="permission is confirmed"):
        parse_feed_configuration(raw)


def test_collection_is_rate_limited_and_persists_article_metadata(
    tmp_path, monkeypatch
) -> None:
    feed = allowed_feed()
    now = datetime(2026, 1, 2, 4, tzinfo=timezone.utc)
    calls = []

    def fake_urlopen(request, timeout):
        calls.append((request, timeout))
        return FakeResponse(RSS_XML)

    monkeypatch.setattr(
        "cricket_media.research.rss.urllib.request.urlopen", fake_urlopen
    )
    with ResearchStore(tmp_path / "research.sqlite3") as store:
        result = collect_feed(feed, store, now=now)

        assert result.fetched_count == 1
        assert result.stored_count == 1
        assert store.article_count() == 1
        saved = store._connection.execute(
            "SELECT source_url, canonical_url, published_at_raw FROM articles"
        ).fetchone()
        assert saved["source_url"].endswith("?utm_source=fixture")
        assert saved["canonical_url"] == "https://example.test/story/one"
        assert saved["published_at_raw"] == "Fri, 02 Jan 2026 03:04:00 GMT"

        with pytest.raises(FeedRateLimitError):
            collect_feed(feed, store, now=now + timedelta(minutes=5))

    assert len(calls) == 1


def test_collection_does_not_store_unrelated_country_headlines(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setattr(
        "cricket_media.research.rss.urllib.request.urlopen",
        lambda request, timeout: FakeResponse(NON_CRICKET_XML),
    )
    now = datetime(2026, 1, 2, 4, tzinfo=timezone.utc)

    with ResearchStore(tmp_path / "research.sqlite3") as store:
        result = collect_feed(allowed_feed(), store, now=now)

        assert result.fetched_count == 1
        assert result.stored_count == 0
        assert store.article_count() == 0


def test_collection_retries_transient_server_errors(
    tmp_path, monkeypatch
) -> None:
    attempts = []
    delays = []

    def flaky_urlopen(request, timeout):
        attempts.append((request, timeout))
        if len(attempts) < 3:
            raise urllib.error.HTTPError(
                request.full_url, 503, "Service unavailable", {}, None
            )
        return FakeResponse(RSS_XML)

    monkeypatch.setattr(
        "cricket_media.research.rss.urllib.request.urlopen", flaky_urlopen
    )
    monkeypatch.setattr("cricket_media.research.rss.time.sleep", delays.append)

    with ResearchStore(tmp_path / "research.sqlite3") as store:
        result = collect_feed(
            allowed_feed(),
            store,
            now=datetime(2026, 1, 2, 4, tzinfo=timezone.utc),
        )

    assert result.stored_count == 1
    assert len(attempts) == 3
    assert delays == [1, 2]


def test_collection_does_not_retry_rate_limited_feed(
    tmp_path, monkeypatch
) -> None:
    attempts = []
    delays = []

    def rate_limited_urlopen(request, timeout):
        attempts.append(request)
        raise urllib.error.HTTPError(
            request.full_url,
            429,
            "Too many requests",
            {"Retry-After": "1200"},
            None,
        )

    monkeypatch.setattr(
        "cricket_media.research.rss.urllib.request.urlopen",
        rate_limited_urlopen,
    )
    monkeypatch.setattr("cricket_media.research.rss.time.sleep", delays.append)

    with ResearchStore(tmp_path / "research.sqlite3") as store:
        with pytest.raises(FeedRateLimitError) as error:
            collect_feed(
                allowed_feed(),
                store,
                now=datetime(2026, 1, 2, 4, tzinfo=timezone.utc),
            )

    assert error.value.retry_after_seconds == 1200
    assert len(attempts) == 1
    assert delays == []
