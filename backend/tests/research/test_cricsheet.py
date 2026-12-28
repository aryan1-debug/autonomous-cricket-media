import json
import zipfile

import pytest

from cricket_media.research.cricsheet import (
    CricsheetTermsError,
    ingest_archive,
    parse_match,
)
from cricket_media.research.storage import ResearchStore


TEST_MATCH = {
    "meta": {"data_version": "TEST-FIXTURE"},
    "info": {
        "dates": ["2026-01-02"],
        "match_type": "T20",
        "gender": "female",
        "teams": ["India", "Australia"],
        "players": {
            "India": ["TEST batter"],
            "Australia": ["TEST bowler"],
        },
        "venue": "TEST FIXTURE Ground",
    },
    "innings": [
        {
            "team": "India",
            "overs": [
                {
                    "over": 0,
                    "deliveries": [
                        {"runs": {"total": 4}, "extras": {}, "wickets": []},
                        {
                            "runs": {"total": 1},
                            "extras": {"wides": 1},
                            "wickets": [],
                        },
                        {
                            "runs": {"total": 1},
                            "extras": {"noballs": 1},
                            "wickets": [{"kind": "bowled", "player_out": "TEST Player"}],
                        },
                    ],
                }
            ],
        }
    ],
}


def test_parse_match_calculates_historical_innings_totals() -> None:
    match, innings = parse_match(
        TEST_MATCH,
        match_id="TEST-MATCH-001",
        archive_name="test-fixture.zip",
    )

    assert match.match_date == "2026-01-02"
    assert match.gender == "female"
    assert match.source_url == "https://cricsheet.org/downloads/"
    assert len(innings) == 1
    assert innings[0].total_runs == 6
    assert innings[0].wickets == 1
    assert innings[0].legal_balls == 1


def test_ingestion_requires_terms_confirmation_before_reading_archive(tmp_path) -> None:
    with ResearchStore(tmp_path / "research.sqlite3") as store:
        with pytest.raises(CricsheetTermsError, match="terms"):
            ingest_archive(
                tmp_path / "not-present.zip",
                store,
                terms_confirmed=False,
            )


def test_ingest_archive_stores_historical_data_idempotently(tmp_path) -> None:
    archive_path = tmp_path / "synthetic-cricsheet.zip"
    with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "TEST-MATCH-001.json",
            json.dumps(TEST_MATCH),
        )
        archive.writestr("README.txt", "Synthetic test data; not a real match.")

    with ResearchStore(tmp_path / "research.sqlite3") as store:
        result = ingest_archive(archive_path, store, terms_confirmed=True)
        again = ingest_archive(archive_path, store, terms_confirmed=True)

        assert result.matches_ingested == 1
        assert result.innings_ingested == 1
        assert again.matches_ingested == 1
        assert store.historical_match_count() == 1
        assert store.known_historical_entities() == (
            "Australia",
            "India",
            "TEST batter",
            "TEST bowler",
        )
        saved = store.historical_innings_for_match("TEST-MATCH-001")
        assert saved[0]["total_runs"] == 6
        assert saved[0]["legal_balls"] == 1


def test_ingest_archive_rejects_oversized_match_json(tmp_path) -> None:
    archive_path = tmp_path / "synthetic-cricsheet.zip"
    with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "TEST-MATCH-001.json",
            json.dumps(TEST_MATCH),
        )

    with ResearchStore(tmp_path / "research.sqlite3") as store:
        with pytest.raises(ValueError, match="size limit"):
            ingest_archive(
                archive_path,
                store,
                terms_confirmed=True,
                max_match_bytes=10,
            )


def test_parse_match_rejects_missing_dates() -> None:
    invalid_match = {
        "info": {"teams": ["TEST A"], "dates": []},
        "innings": [{"team": "TEST A", "overs": []}],
    }

    with pytest.raises(ValueError, match="valid match date"):
        parse_match(
            invalid_match,
            match_id="TEST-INVALID",
            archive_name="fixture.zip",
        )


def test_parse_match_rejects_invalid_date() -> None:
    invalid_match = {
        "info": {
            "teams": ["TEST A"],
            "dates": ["not-a-date"],
        },
        "innings": [{"team": "TEST A", "overs": []}],
    }

    with pytest.raises(ValueError, match="invalid match date"):
        parse_match(
            invalid_match,
            match_id="TEST-INVALID-DATE",
            archive_name="fixture.zip",
        )
