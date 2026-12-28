from datetime import datetime, timezone

from cricket_media.research.models import Article, RSSFeed
from cricket_media.research.storage import ResearchStore


def test_article_storage_preserves_source_and_publication_timestamps(tmp_path) -> None:
    feed = RSSFeed(
        name="Permitted test feed",
        url="https://example.test/cricket.xml",
        terms_url="https://example.test/terms",
        commercial_use_allowed=True,
    )
    article = Article(
        source_name=feed.name,
        feed_url=feed.url,
        title="TEST FIXTURE: Cricket headline",
        url="https://example.test/story/1",
        summary="Synthetic test data; not a real story.",
        published_at=datetime(2026, 1, 2, 3, 4, tzinfo=timezone.utc),
        published_at_raw="Fri, 02 Jan 2026 03:04:00 GMT",
        fetched_at=datetime(2026, 1, 2, 3, 5, tzinfo=timezone.utc),
    )

    with ResearchStore(tmp_path / "research.sqlite3") as store:
        source_key = store.upsert_feed(feed)
        article_id = store.save_article(source_key, article, "news", ())
        saved = store.article_by_id(article_id)

        assert store.article_count() == 1
        assert saved["canonical_url"] == article.url
        assert saved["published_at_raw"] == article.published_at_raw
        assert saved["published_at"] == "2026-01-02T03:04:00+00:00"


def test_reingesting_same_source_url_updates_instead_of_duplicating(tmp_path) -> None:
    feed = RSSFeed(
        name="Permitted test feed",
        url="https://example.test/cricket.xml",
        terms_url="https://example.test/terms",
        commercial_use_allowed=True,
    )
    article = Article(
        source_name=feed.name,
        feed_url=feed.url,
        title="TEST FIXTURE: Cricket headline",
        url="https://example.test/story/1",
        summary="First synthetic version.",
        published_at=None,
        published_at_raw="",
        fetched_at=datetime(2026, 1, 2, 3, 5, tzinfo=timezone.utc),
    )

    with ResearchStore(tmp_path / "research.sqlite3") as store:
        source_key = store.upsert_feed(feed)
        first_id = store.save_article(source_key, article, "news", ())
        updated_id = store.save_article(
            source_key,
            Article(**{**article.__dict__, "summary": "Updated synthetic version."}),
            "news",
            (),
        )

        assert first_id == updated_id
        assert store.article_count() == 1
