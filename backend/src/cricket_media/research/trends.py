import csv
import urllib.parse
from datetime import date, datetime, timezone
from pathlib import Path

from cricket_media.research.models import TrendObservation
from cricket_media.research.storage import ResearchStore

GOOGLE_TRENDS_ALPHA_URL = "https://developers.google.com/search/apis/trends"
GOOGLE_TRENDS_EXPLORE_URL = "https://trends.google.com/trends/explore"


class TrendsUnavailableError(RuntimeError):
    pass


def official_api_status() -> dict[str, str | bool]:
    return {
        "status": "unsupported_public_access",
        "supported": False,
        "reason": (
            "Google Trends API is a limited alpha. No public API client is configured; "
            "unofficial scraping is intentionally disabled."
        ),
        "documentation_url": GOOGLE_TRENDS_ALPHA_URL,
    }


def collect_official_api(*args: object, **kwargs: object) -> None:
    raise TrendsUnavailableError(str(official_api_status()["reason"]))


def import_manual_csv(
    csv_path: str | Path,
    query: str,
    store: ResearchStore,
    *,
    geography: str = "IN",
    imported_at: datetime | None = None,
) -> int:
    if not query.strip():
        raise ValueError("A query is required to label the Trends export.")
    if not geography.strip():
        raise ValueError("Geography is required to label the Trends export.")
    imported_at = imported_at or datetime.now(timezone.utc)
    if imported_at.tzinfo is None:
        imported_at = imported_at.replace(tzinfo=timezone.utc)
    else:
        imported_at = imported_at.astimezone(timezone.utc)

    text = Path(csv_path).read_text(encoding="utf-8-sig")
    rows = list(csv.reader(text.splitlines()))
    header_index, date_index, interest_index = _find_header(rows, query)
    header = rows[header_index]
    query_label = query.strip()
    if interest_index < len(header) and header[interest_index].strip():
        query_label = query.strip()
    source_url = (
        f"{GOOGLE_TRENDS_EXPLORE_URL}?"
        + urllib.parse.urlencode({"q": query.strip(), "geo": geography.upper()})
    )

    stored = 0
    for row_number, row in enumerate(rows[header_index + 1 :], start=header_index + 2):
        if not row or not any(cell.strip() for cell in row):
            continue
        if len(row) <= max(date_index, interest_index):
            raise ValueError(f"Trends CSV row {row_number} has missing columns.")
        raw_period = row[date_index].strip()
        raw_interest = row[interest_index].strip()
        if raw_period.casefold() in {"", "average", "total"}:
            continue
        period = _normalize_period(raw_period)
        try:
            interest = int(raw_interest)
        except ValueError as exc:
            raise ValueError(
                f"Trends CSV row {row_number} has a non-integer interest value."
            ) from exc
        if not 0 <= interest <= 100:
            raise ValueError(
                f"Trends CSV row {row_number} interest must be between 0 and 100."
            )
        store.save_trend_observation(
            TrendObservation(
                query=query_label,
                period=period,
                interest=interest,
                geography=geography.upper(),
                source_mode="manual_csv_export",
                source_url=source_url,
                imported_at=imported_at,
            )
        )
        stored += 1
    return stored


def _find_header(
    rows: list[list[str]], query: str
) -> tuple[int, int, int]:
    date_headers = {"date", "week", "month", "day"}
    for row_index, row in enumerate(rows):
        if len(row) < 2 or row[0].strip().casefold() not in date_headers:
            continue
        matching = [
            index
            for index, cell in enumerate(row[1:], start=1)
            if query.casefold() in cell.casefold()
            or "interest" in cell.casefold()
        ]
        matching = [index for index in matching if "ispartial" not in row[index].casefold()]
        if len(matching) == 1:
            return row_index, 0, matching[0]
        data_columns = [
            index
            for index in range(1, len(row))
            if "ispartial" not in row[index].casefold()
        ]
        if len(data_columns) == 1:
            return row_index, 0, data_columns[0]
        raise ValueError(
            "Trends CSV has multiple query columns; export one query per file."
        )
    raise ValueError(
        "Could not find a Trends CSV header. Expected a Date/Week/Month column "
        "and one query or Interest column."
    )


def _normalize_period(value: str) -> str:
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        for pattern in ("%m/%d/%Y", "%Y/%m/%d"):
            try:
                return datetime.strptime(value, pattern).date().isoformat()
            except ValueError:
                continue
    raise ValueError(f"Unsupported Trends date value: {value!r}.")
