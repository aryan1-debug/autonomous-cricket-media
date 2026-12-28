import json
import zipfile
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from cricket_media.research.models import HistoricalInnings, HistoricalMatch
from cricket_media.research.storage import ResearchStore

CRICSHEET_DOWNLOADS_URL = "https://cricsheet.org/downloads/"
MAX_MATCH_JSON_BYTES = 8 * 1024 * 1024
MAX_ARCHIVE_JSON_BYTES = 2 * 1024 * 1024 * 1024


class CricsheetTermsError(PermissionError):
    pass


@dataclass(frozen=True)
class CricsheetIngestResult:
    matches_ingested: int
    innings_ingested: int
    archive_name: str


def ingest_archive(
    archive_path: str | Path,
    store: ResearchStore,
    *,
    terms_confirmed: bool,
    max_match_bytes: int = MAX_MATCH_JSON_BYTES,
    max_archive_bytes: int = MAX_ARCHIVE_JSON_BYTES,
) -> CricsheetIngestResult:
    if not terms_confirmed:
        raise CricsheetTermsError(
            "Confirm Cricsheet's current usage and attribution terms before ingesting."
        )
    archive = Path(archive_path)
    if not archive.is_file() or archive.suffix.casefold() != ".zip":
        raise ValueError("Provide a local Cricsheet .zip archive.")
    if max_match_bytes <= 0 or max_archive_bytes <= 0:
        raise ValueError("Archive size limits must be positive.")

    matches_ingested = 0
    innings_ingested = 0
    archive_name = archive.name
    with zipfile.ZipFile(archive) as zipped:
        json_members = [
            item
            for item in zipped.infolist()
            if not item.is_dir() and item.filename.casefold().endswith(".json")
        ]
        if not json_members:
            raise ValueError("The archive contains no Cricsheet JSON match files.")
        total_uncompressed_bytes = sum(item.file_size for item in json_members)
        if total_uncompressed_bytes > max_archive_bytes:
            raise ValueError(
                "Archive JSON exceeds the configured total uncompressed-size limit."
            )

        for member in json_members:
            if member.file_size > max_match_bytes:
                raise ValueError(
                    f"Match file {Path(member.filename).name!r} exceeds the per-match size limit."
                )
            with zipped.open(member, "r") as source:
                payload = source.read(max_match_bytes + 1)
            if len(payload) > max_match_bytes:
                raise ValueError(
                    f"Match file {Path(member.filename).name!r} exceeds the per-match size limit."
                )
            try:
                document = json.loads(payload)
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise ValueError(
                    f"Match file {Path(member.filename).name!r} is not valid JSON."
                ) from exc
            match, innings = parse_match(
                document,
                match_id=Path(member.filename).stem,
                archive_name=archive_name,
            )
            store.save_historical_match(match, innings, commit=False)
            matches_ingested += 1
            innings_ingested += len(innings)
            if matches_ingested % 100 == 0:
                store.commit()

    store.commit()
    return CricsheetIngestResult(matches_ingested, innings_ingested, archive_name)


def parse_match(
    document: Any,
    *,
    match_id: str,
    archive_name: str,
) -> tuple[HistoricalMatch, tuple[HistoricalInnings, ...]]:
    if not isinstance(document, dict):
        raise ValueError(f"Cricsheet match {match_id!r} must be a JSON object.")
    info = document.get("info")
    if not isinstance(info, dict):
        raise ValueError(f"Cricsheet match {match_id!r} has no info object.")
    dates = info.get("dates")
    if not isinstance(dates, list) or not dates or not isinstance(dates[0], str):
        raise ValueError(f"Cricsheet match {match_id!r} has no valid match date.")
    try:
        date.fromisoformat(dates[0])
    except ValueError as exc:
        raise ValueError(
            f"Cricsheet match {match_id!r} has an invalid match date."
        ) from exc
    teams = info.get("teams")
    if not isinstance(teams, list) or not teams or not all(
        isinstance(team, str) and team.strip() for team in teams
    ):
        raise ValueError(f"Cricsheet match {match_id!r} has no valid teams.")
    players = _players_from_info(info.get("players", {}), match_id)
    innings_documents = document.get("innings")
    if not isinstance(innings_documents, list) or not innings_documents:
        raise ValueError(f"Cricsheet match {match_id!r} has no innings data.")

    meta = document.get("meta")
    dataset_version = (
        str(meta.get("data_version", "unknown"))
        if isinstance(meta, dict)
        else "unknown"
    )
    match = HistoricalMatch(
        match_id=match_id,
        match_date=dates[0],
        match_type=str(info.get("match_type", "unknown")),
        gender=str(info.get("gender", "unknown")),
        teams=tuple(teams),
        players=players,
        venue=str(info.get("venue", "")),
        source_archive=archive_name,
        source_url=CRICSHEET_DOWNLOADS_URL,
        dataset_version=dataset_version,
    )

    parsed_innings = []
    for innings_number, innings_document in enumerate(innings_documents, start=1):
        if not isinstance(innings_document, dict):
            raise ValueError(
                f"Cricsheet match {match_id!r} innings {innings_number} is invalid."
            )
        team = innings_document.get("team")
        overs = innings_document.get("overs")
        if not isinstance(team, str) or not isinstance(overs, list):
            raise ValueError(
                f"Cricsheet match {match_id!r} innings {innings_number} is incomplete."
            )
        runs_total = 0
        wickets_total = 0
        legal_balls = 0
        for over in overs:
            if not isinstance(over, dict) or not isinstance(over.get("deliveries"), list):
                raise ValueError(
                    f"Cricsheet match {match_id!r} has an invalid over."
                )
            for delivery in over["deliveries"]:
                if not isinstance(delivery, dict):
                    raise ValueError(
                        f"Cricsheet match {match_id!r} has an invalid delivery."
                    )
                runs = delivery.get("runs")
                if not isinstance(runs, dict):
                    raise ValueError(
                        f"Cricsheet match {match_id!r} has a delivery without runs."
                    )
                runs_total += _nonnegative_int(runs.get("total"), "runs.total")
                extras = delivery.get("extras", {})
                if not isinstance(extras, dict):
                    raise ValueError(
                        f"Cricsheet match {match_id!r} has invalid extras."
                    )
                if not extras.get("wides") and not extras.get("noballs"):
                    legal_balls += 1
                wickets = delivery.get("wickets", [])
                if not isinstance(wickets, list):
                    raise ValueError(
                        f"Cricsheet match {match_id!r} has invalid wickets data."
                    )
                wickets_total += len(wickets)
        parsed_innings.append(
            HistoricalInnings(
                match_id=match_id,
                innings_number=innings_number,
                team=team,
                total_runs=runs_total,
                wickets=wickets_total,
                legal_balls=legal_balls,
            )
        )

    return match, tuple(parsed_innings)


def _nonnegative_int(value: Any, label: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ValueError(f"Cricsheet field {label} must be a non-negative integer.")
    return value


def _players_from_info(value: Any, match_id: str) -> tuple[str, ...]:
    if not isinstance(value, dict):
        raise ValueError(f"Cricsheet match {match_id!r} has invalid player data.")
    players = []
    for team_players in value.values():
        if not isinstance(team_players, list) or not all(
            isinstance(player, str) and player.strip() for player in team_players
        ):
            raise ValueError(f"Cricsheet match {match_id!r} has invalid player names.")
        players.extend(player.strip() for player in team_players)
    return tuple(sorted(set(players), key=str.casefold))
