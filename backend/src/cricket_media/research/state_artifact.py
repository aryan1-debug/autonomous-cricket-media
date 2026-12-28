import argparse
import io
import json
import os
import sqlite3
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from cricket_media.config import settings

ARTIFACT_NAME = "cricket-research-state"
DATABASE_FILENAME = "research.sqlite3"
ENCRYPTED_FILENAME = "research.sqlite3.fernet"
MAX_DATABASE_BYTES = 30 * 1024 * 1024
MAX_ENCRYPTED_BYTES = MAX_DATABASE_BYTES * 4 // 3 + 1024 * 1024
MAX_ARCHIVE_BYTES = MAX_ENCRYPTED_BYTES + 1024 * 1024
GITHUB_API = "https://api.github.com"
REDIRECT_CODES = frozenset({301, 302, 303, 307, 308})


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Encrypt or restore the SQLite research state artifact."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    restore_parser = commands.add_parser(
        "restore", help="Restore the latest successful run's encrypted database."
    )
    restore_parser.add_argument("--workflow-file", default="cricket-daily.yml")
    package_parser = commands.add_parser(
        "package", help="Encrypt the database for GitHub Actions artifact storage."
    )
    package_parser.add_argument("--output", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        key = _key_from_environment(required=args.command == "package")
        if args.command == "restore":
            restored = restore_latest_state(
                database_path=settings.research_database_path,
                key=key,
                workflow_file=args.workflow_file,
            )
            if not restored:
                print("No prior research-state artifact found; starting with an empty database.")
            return 0
        package_database(
            settings.research_database_path,
            args.output,
            key,
        )
        print("Encrypted research database is ready for artifact upload.")
        return 0
    except (OSError, ValueError, RuntimeError, zipfile.BadZipFile) as exc:
        print(f"Research-state operation failed: {exc}", file=sys.stderr)
        return 2


def package_database(
    database_path: str | Path,
    output_path: str | Path,
    key: bytes,
) -> None:
    database = Path(database_path)
    if not database.is_file():
        raise ValueError(f"Research database does not exist: {database}")
    if database.stat().st_size > MAX_DATABASE_BYTES:
        raise ValueError(
            f"Research database exceeds the {MAX_DATABASE_BYTES // (1024 * 1024)} MiB state limit."
        )

    connection = sqlite3.connect(database)
    try:
        connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        integrity = connection.execute("PRAGMA integrity_check").fetchone()
    finally:
        connection.close()
    if integrity is None or integrity[0] != "ok":
        raise ValueError("Research database failed SQLite integrity_check.")

    raw_database = database.read_bytes()
    if len(raw_database) > MAX_DATABASE_BYTES:
        raise ValueError(
            f"Research database exceeds the {MAX_DATABASE_BYTES // (1024 * 1024)} MiB state limit."
        )
    encrypted = Fernet(key).encrypt(raw_database)
    if len(encrypted) > MAX_ENCRYPTED_BYTES:
        raise ValueError("Encrypted research database exceeds the artifact size limit.")

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_name(f"{output.name}.tmp")
    try:
        temporary.write_bytes(encrypted)
        os.replace(temporary, output)
    finally:
        if temporary.exists():
            temporary.unlink()


def restore_latest_state(
    *,
    database_path: str | Path,
    key: bytes | None,
    workflow_file: str,
) -> bool:
    repository = os.environ.get("GITHUB_REPOSITORY")
    token = os.environ.get("GITHUB_TOKEN")
    current_run_id = os.environ.get("GITHUB_RUN_ID")
    branch = os.environ.get("GITHUB_REF_NAME")
    if not repository or not token or not current_run_id or not branch:
        raise ValueError("GitHub Actions repository, token, run, or branch context is missing.")

    query = urllib.parse.urlencode(
        {"status": "completed", "per_page": 50, "branch": branch}
    )
    workflow = urllib.parse.quote(workflow_file, safe="")
    runs_url = (
        f"{GITHUB_API}/repos/{repository}/actions/workflows/{workflow}/runs?{query}"
    )
    runs = _get_json(runs_url, token).get("workflow_runs", [])
    for run in runs:
        if str(run.get("id")) == current_run_id or run.get("conclusion") != "success":
            continue
        artifacts_url = (
            f"{GITHUB_API}/repos/{repository}/actions/runs/{run['id']}/artifacts"
            "?per_page=100"
        )
        artifacts = _get_json(artifacts_url, token).get("artifacts", [])
        artifact = next(
            (
                item
                for item in artifacts
                if item.get("name") == ARTIFACT_NAME and not item.get("expired")
            ),
            None,
        )
        if artifact is None:
            continue
        if artifact.get("size_in_bytes", 0) > MAX_ARCHIVE_BYTES:
            raise ValueError("Stored research-state artifact exceeds the configured size limit.")
        archive_url = (
            f"{GITHUB_API}/repos/{repository}/actions/artifacts/{artifact['id']}/zip"
        )
        archive = _download_artifact(archive_url, token)
        encrypted = _extract_encrypted_database(archive)
        if key is None:
            raise ValueError(
                "CRICKET_RESEARCH_STATE_KEY is required to decrypt the stored database."
            )
        restore_database(database_path, encrypted, key)
        print(f"Restored encrypted research state from workflow run {run['id']}.")
        return True
    return False


def restore_database(
    database_path: str | Path,
    encrypted: bytes,
    key: bytes,
) -> None:
    if len(encrypted) > MAX_ENCRYPTED_BYTES:
        raise ValueError("Encrypted research database exceeds the configured size limit.")
    try:
        raw_database = Fernet(key).decrypt(encrypted)
    except InvalidToken as exc:
        raise ValueError("Stored research-state artifact could not be decrypted.") from exc
    if len(raw_database) > MAX_DATABASE_BYTES:
        raise ValueError("Decrypted research database exceeds the configured size limit.")

    database = Path(database_path)
    if database.exists() and database.stat().st_size:
        raise ValueError(f"Refusing to overwrite an existing research database: {database}")
    database.parent.mkdir(parents=True, exist_ok=True)
    temporary = database.with_name(f"{database.name}.restore-tmp")
    try:
        temporary.write_bytes(raw_database)
        connection = sqlite3.connect(temporary)
        try:
            integrity = connection.execute("PRAGMA integrity_check").fetchone()
        finally:
            connection.close()
        if integrity is None or integrity[0] != "ok":
            raise ValueError("Restored database failed SQLite integrity_check.")
        os.replace(temporary, database)
    finally:
        if temporary.exists():
            temporary.unlink()


def _extract_encrypted_database(archive: bytes) -> bytes:
    if len(archive) > MAX_ARCHIVE_BYTES:
        raise ValueError("Downloaded research-state artifact exceeds the size limit.")
    with zipfile.ZipFile(io.BytesIO(archive)) as zipped:
        files = [entry for entry in zipped.infolist() if not entry.is_dir()]
        if len(files) != 1 or files[0].filename != ENCRYPTED_FILENAME:
            raise ValueError("Research-state artifact has an unexpected file layout.")
        if files[0].file_size > MAX_ENCRYPTED_BYTES:
            raise ValueError("Encrypted database in artifact exceeds the size limit.")
        with zipped.open(files[0]) as encrypted_file:
            return _read_limited(encrypted_file, MAX_ENCRYPTED_BYTES)


def _get_json(url: str, token: str) -> dict:
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    try:
        with _open_without_redirect(request) as response:
            payload = response.read(2 * 1024 * 1024 + 1)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"GitHub API request failed with HTTP {exc.code}.") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError("GitHub API request failed due to a network error.") from exc
    if len(payload) > 2 * 1024 * 1024:
        raise ValueError("GitHub API response exceeds the configured size limit.")
    data = json.loads(payload)
    if not isinstance(data, dict):
        raise ValueError("GitHub API returned an unexpected response.")
    return data


def _download_artifact(url: str, token: str) -> bytes:
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    try:
        with _open_without_redirect(request) as response:
            return _read_limited(response, MAX_ARCHIVE_BYTES)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(
            f"Research-state artifact download failed with HTTP {exc.code}."
        ) from exc
    except urllib.error.URLError as exc:
        raise RuntimeError("Research-state artifact download failed due to a network error.") from exc


def _open_without_redirect(request: urllib.request.Request):
    opener = urllib.request.build_opener(_NoRedirect())
    try:
        return opener.open(request, timeout=30)
    except urllib.error.HTTPError as exc:
        if exc.code not in REDIRECT_CODES:
            raise
        location = exc.headers.get("Location")
        exc.close()
        if not location:
            raise ValueError("Artifact download redirect has no destination.")
        parsed = urllib.parse.urlsplit(location)
        if parsed.scheme != "https" or not parsed.hostname:
            raise ValueError("Artifact download redirect must use HTTPS.")
        return urllib.request.urlopen(location, timeout=30)


def _read_limited(response, limit: int) -> bytes:
    chunks = []
    total = 0
    while True:
        chunk = response.read(min(64 * 1024, limit + 1 - total))
        if not chunk:
            break
        total += len(chunk)
        if total > limit:
            raise ValueError("Downloaded research-state artifact exceeds the size limit.")
        chunks.append(chunk)
    return b"".join(chunks)


def _key_from_environment(*, required: bool) -> bytes | None:
    raw_key = os.environ.get("CRICKET_RESEARCH_STATE_KEY")
    if not raw_key:
        if required:
            raise ValueError("CRICKET_RESEARCH_STATE_KEY is required for encrypted state storage.")
        return None
    return raw_key.encode("ascii")


if __name__ == "__main__":
    raise SystemExit(main())
