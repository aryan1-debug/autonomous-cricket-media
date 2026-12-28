import io
import sqlite3
import urllib.error
import urllib.request
import zipfile

import pytest
from cryptography.fernet import Fernet

from cricket_media.research.state_artifact import (
    ENCRYPTED_FILENAME,
    MAX_DATABASE_BYTES,
    _extract_encrypted_database,
    _open_without_redirect,
    package_database,
    restore_database,
)


def create_database(path) -> None:
    connection = sqlite3.connect(path)
    try:
        connection.execute("CREATE TABLE sample (value TEXT NOT NULL)")
        connection.execute("INSERT INTO sample (value) VALUES ('preserved-state')")
        connection.commit()
    finally:
        connection.close()


def test_state_database_round_trips_as_encrypted_artifact(tmp_path) -> None:
    key = Fernet.generate_key()
    database = tmp_path / "source.sqlite3"
    encrypted_file = tmp_path / ENCRYPTED_FILENAME
    restored_database = tmp_path / "restored.sqlite3"
    create_database(database)

    package_database(database, encrypted_file, key)
    encrypted = encrypted_file.read_bytes()
    archive_buffer = io.BytesIO()
    with zipfile.ZipFile(archive_buffer, "w") as archive:
        archive.writestr(ENCRYPTED_FILENAME, encrypted)

    extracted = _extract_encrypted_database(archive_buffer.getvalue())
    restore_database(restored_database, extracted, key)

    connection = sqlite3.connect(restored_database)
    try:
        result = connection.execute("SELECT value FROM sample").fetchone()
    finally:
        connection.close()
    assert result == ("preserved-state",)
    assert b"preserved-state" not in encrypted


def test_restore_refuses_to_overwrite_existing_database(tmp_path) -> None:
    key = Fernet.generate_key()
    database = tmp_path / "research.sqlite3"
    database.write_bytes(b"existing")

    with pytest.raises(ValueError, match="Refusing to overwrite"):
        restore_database(database, Fernet(key).encrypt(b"not a database"), key)

    assert database.read_bytes() == b"existing"


def test_restore_rejects_artifact_encrypted_with_another_key(tmp_path) -> None:
    key = Fernet.generate_key()
    wrong_key = Fernet.generate_key()
    database = tmp_path / "research.sqlite3"
    encrypted = Fernet(wrong_key).encrypt(b"bad")

    with pytest.raises(ValueError, match="could not be decrypted"):
        restore_database(database, encrypted, key)

    assert not database.exists()


def test_package_rejects_database_larger_than_configured_limit(tmp_path) -> None:
    database = tmp_path / "oversized.sqlite3"
    with database.open("wb") as file:
        file.truncate(MAX_DATABASE_BYTES + 1)

    with pytest.raises(ValueError, match="exceeds the 30 MiB"):
        package_database(database, tmp_path / "state.fernet", Fernet.generate_key())


def test_artifact_requires_exactly_one_encrypted_database_file() -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("unexpected.txt", b"no database")

    with pytest.raises(ValueError, match="unexpected file layout"):
        _extract_encrypted_database(buffer.getvalue())


def test_artifact_redirect_does_not_forward_github_authorization(
    monkeypatch,
) -> None:
    class RedirectingOpener:
        def open(self, request, timeout):
            raise urllib.error.HTTPError(
                request.full_url,
                302,
                "Found",
                {"Location": "https://artifact-storage.example.test/download"},
                None,
            )

    downloads = []

    def open_signed_url(url, timeout):
        downloads.append((url, timeout))
        return io.BytesIO(b"archive")

    monkeypatch.setattr(
        "cricket_media.research.state_artifact.urllib.request.build_opener",
        lambda handler: RedirectingOpener(),
    )
    monkeypatch.setattr(
        "cricket_media.research.state_artifact.urllib.request.urlopen",
        open_signed_url,
    )
    request = urllib.request.Request(
        "https://api.github.com/repos/example/repo/actions/artifacts/1/zip",
        headers={"Authorization": "Bearer do-not-forward"},
    )

    response = _open_without_redirect(request)

    assert response.read() == b"archive"
    assert downloads == [
        ("https://artifact-storage.example.test/download", 30)
    ]
