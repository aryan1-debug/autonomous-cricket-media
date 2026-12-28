from cricket_media.research.cli import main


def test_report_command_creates_empty_report_without_fabricated_items(tmp_path) -> None:
    database = tmp_path / "research.sqlite3"
    output = tmp_path / "reports" / "daily.md"

    result = main(
        [
            "--db",
            str(database),
            "report",
            "--date",
            "2026-01-02",
            "--output",
            str(output),
        ]
    )

    assert result == 0
    content = output.read_text(encoding="utf-8")
    assert "No qualifying opportunities" in content


def test_run_with_no_approved_feeds_reports_historical_or_empty_data(
    tmp_path, monkeypatch, capsys
) -> None:
    monkeypatch.chdir(tmp_path)

    result = main(
        [
            "--db",
            str(tmp_path / "research.sqlite3"),
            "run",
            "--date",
            "2026-01-02",
        ]
    )

    output = capsys.readouterr().out
    assert result == 0
    assert "No RSS feeds configured" in output
    assert "No qualifying opportunities" in (
        tmp_path / "reports" / "research-2026-01-02.md"
    ).read_text(encoding="utf-8")


def test_cricsheet_cli_requires_explicit_terms_confirmation(
    tmp_path, capsys
) -> None:
    result = main(
        [
            "--db",
            str(tmp_path / "research.sqlite3"),
            "ingest-cricsheet",
            "--archive",
            str(tmp_path / "not-present.zip"),
        ]
    )

    assert result == 2
    assert "Confirm Cricsheet's current usage and attribution terms" in (
        capsys.readouterr().err
    )
