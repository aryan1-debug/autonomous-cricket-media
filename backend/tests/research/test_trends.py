from datetime import datetime, timezone

import pytest

from cricket_media.research.storage import ResearchStore
from cricket_media.research.trends import (
    TrendsUnavailableError,
    collect_official_api,
    import_manual_csv,
    official_api_status,
)


def test_official_api_is_clearly_marked_unavailable_without_alpha_access() -> None:
    status = official_api_status()

    assert status["supported"] is False
    assert status["status"] == "unsupported_public_access"
    with pytest.raises(TrendsUnavailableError, match="limited alpha"):
        collect_official_api()


def test_manual_csv_import_persists_labeled_interest_values(tmp_path) -> None:
    csv_path = tmp_path / "test-trends.csv"
    csv_path.write_text(
        "Category: All categories\n"
        "\n"
        "Week,TEST cricket, isPartial\n"
        "2026-01-04,43,false\n"
        "2026-01-11,75,false\n",
        encoding="utf-8",
    )
    imported_at = datetime(2026, 1, 12, tzinfo=timezone.utc)

    with ResearchStore(tmp_path / "research.sqlite3") as store:
        count = import_manual_csv(
            csv_path,
            "TEST cricket",
            store,
            geography="in",
            imported_at=imported_at,
        )
        row = store._connection.execute(
            "SELECT query, period, interest, geography, source_mode, source_url "
            "FROM trend_observations ORDER BY period LIMIT 1"
        ).fetchone()

    assert count == 2
    assert row["query"] == "TEST cricket"
    assert row["period"] == "2026-01-04"
    assert row["interest"] == 43
    assert row["geography"] == "IN"
    assert row["source_mode"] == "manual_csv_export"
    assert "trends.google.com" in row["source_url"]


@pytest.mark.parametrize(
    ("csv_content", "error"),
    [
        ("No header here\n1,2\n", "Could not find"),
        ("Week,TEST\n2026-01-01,101\n", "between 0 and 100"),
        ("Week,TEST\nnot-a-date,42\n", "Unsupported Trends date"),
        ("Week,Other,Another\n2026-01-01,42,71\n", "multiple query columns"),
    ],
)
def test_manual_csv_rejects_malformed_or_ambiguous_data(
    tmp_path, csv_content, error
) -> None:
    csv_path = tmp_path / "bad-trends.csv"
    csv_path.write_text(csv_content, encoding="utf-8")

    with ResearchStore(tmp_path / "research.sqlite3") as store:
        with pytest.raises(ValueError, match=error):
            import_manual_csv(csv_path, "TEST", store)
