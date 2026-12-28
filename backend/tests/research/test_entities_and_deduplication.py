from cricket_media.research.deduplication import (
    canonicalize_url,
    dedupe_key,
    find_duplicate,
    normalize_title,
    title_similarity,
)
from cricket_media.research.entities import (
    classify_topic,
    extract_entities,
    is_cricket_related,
)
from cricket_media.research.models import TopicCategory


def test_url_canonicalization_drops_tracking_and_fragments() -> None:
    assert canonicalize_url(
        "https://EXAMPLE.test/story/1/?utm_source=feed&fbclid=abc#stats"
    ) == "https://example.test/story/1"


def test_title_normalization_and_similarity_find_near_duplicates() -> None:
    left = "India's record win over Australia in the third Test"
    right = "India record win over Australia third Test"

    assert normalize_title(left) == normalize_title(right)
    assert title_similarity(left, right) == 1.0
    assert find_duplicate(right, ((7, left),)) == 7
    assert dedupe_key(left) == dedupe_key(right)


def test_entity_extraction_uses_known_teams_and_supplied_cricsheet_names() -> None:
    entities = extract_entities(
        "India face Australia as Smriti Mandhana returns",
        known_entities=("Smriti Mandhana",),
    )

    assert entities == ("Australia", "India", "Smriti Mandhana")


def test_topic_classification_supports_all_requested_categories() -> None:
    cases = {
        "India announce squad for next series": TopicCategory.NEWS,
        "statistics show batting average comparison": TopicCategory.STATISTICS,
        "a history of test cricket years ago": TopicCategory.HISTORY,
        "player breaks the highest score record": TopicCategory.RECORDS,
        "IPL franchise signs player": TopicCategory.IPL,
        "ODI world cup international cricket": TopicCategory.INTERNATIONAL,
        "women's cricket world cup": TopicCategory.WOMENS,
        "disciplinary dispute after match": TopicCategory.CONTROVERSIES,
        "media rights and sponsorship revenue": TopicCategory.BUSINESS,
    }

    for text, expected in cases.items():
        assert classify_topic(text) == expected


def test_invalid_or_non_https_source_url_is_rejected() -> None:
    try:
        canonicalize_url("http://example.test/story")
    except ValueError as exc:
        assert "HTTPS" in str(exc)
    else:
        raise AssertionError("Expected HTTP source URL to be rejected.")


def test_cricket_filter_does_not_accept_country_mentions_alone() -> None:
    assert not is_cricket_related("India announce a new transport policy")
    assert is_cricket_related(
        "TEST FIXTURE: Smriti Mandhana signs a new contract",
        known_entities=("Smriti Mandhana",),
    )
