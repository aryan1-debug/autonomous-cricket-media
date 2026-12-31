import json

import pytest

from cricket_media.video.production import package_opportunity, write_package_files


def sample_row():
    return {
        "title": "Historical T20 innings: India scored 240 against Australia",
        "category": "statistics",
        "evidence_kind": "historical",
        "evidence_note": "Historical Cricsheet archive only; match date 2026-01-01; not a world record.",
        "score_components_json": json.dumps({"wickets_lost": 4}),
        "entities_json": json.dumps(["India", "Australia"]),
        "source_urls_json": json.dumps(["https://cricsheet.org/"]),
    }


def test_package_opportunity_keeps_historical_sources_and_hook_cards():
    package = package_opportunity(sample_row())

    assert "२४०" in package.narration
    assert package.source_urls == ("https://cricsheet.org/",)
    assert len(package.cards) == 6
    from cricket_media.video.editorial import HOOK_PATTERNS
    assert package.cards[0].eyebrow in {item[0] for item in HOOK_PATTERNS}
    assert package.cards[-1].eyebrow == "NEXT STORY MISS MAT KARNA"


def test_india_cricket_topic_filter_accepts_india_and_ipl_but_rejects_unrelated_matches():
    from cricket_media.research.cli import _is_india_cricket_topic

    assert _is_india_cricket_topic(sample_row())
    ipl = sample_row()
    ipl["title"] = "Mumbai Indians vs Chennai Super Kings: close finish"
    ipl["entities_json"] = json.dumps(["Mumbai Indians", "Chennai Super Kings"])
    assert _is_india_cricket_topic(ipl)
    overseas = sample_row()
    overseas["title"] = "Historical ODI innings: Australia scored 300 against England"
    overseas["entities_json"] = json.dumps(["Australia", "England"])
    assert not _is_india_cricket_topic(overseas)


def test_package_rejects_missing_or_non_https_sources():
    row = sample_row()
    row["source_urls_json"] = "[]"
    with pytest.raises(ValueError, match="HTTPS source"):
        package_opportunity(row)

    row["source_urls_json"] = json.dumps(["http://example.com"])
    with pytest.raises(ValueError, match="HTTPS source"):
        package_opportunity(row)


def test_write_package_files_creates_script_subtitles_and_sources(tmp_path):
    package = package_opportunity(sample_row())
    paths = write_package_files(package, tmp_path)

    assert set(paths) == {"script", "subtitles", "sources", "metadata", "render_props", "voice_engine"}
    assert paths["voice_engine"].is_file()
    assert "Voiceover" in paths["script"].read_text(encoding="utf-8")
    assert "-->" in paths["subtitles"].read_text(encoding="utf-8")
    assert "https://cricsheet.org/" in paths["sources"].read_text(encoding="utf-8")
    metadata = json.loads(paths["metadata"].read_text(encoding="utf-8"))
    assert metadata["privacy_status"] == "private"
    assert metadata["category_id"] == "17"
    assert metadata["render_props"]["team"] == "India"
    assert metadata["render_props"]["opponent"] == "Australia"
    assert metadata["render_props"]["runs"] == 240
    assert metadata["render_props"]["durationSeconds"] > 0
    assert paths["render_props"].is_file()
    assert "https://cricsheet.org/" in metadata["description"]

def test_historical_package_includes_required_cricsheet_attribution(tmp_path):
    package = package_opportunity(sample_row())
    paths = write_package_files(package, tmp_path)

    script = paths["script"].read_text(encoding="utf-8")
    sources = paths["sources"].read_text(encoding="utf-8")
    assert "Cricsheet.org" in script
    assert "ODC-BY 1.0" in script
    assert "https://opendatacommons.org/licenses/by/1-0/" in sources



def test_subtitles_are_distributed_across_actual_voice_duration():
    from cricket_media.video.production import _to_srt

    subtitles = _to_srt("one two three four five six seven eight nine ten", 7.25)
    cues = [line for line in subtitles.splitlines() if " --> " in line]
    assert len(cues) == 2
    assert cues[-1].endswith("00:00:07,250")



def test_caption_parser_reads_timed_hindi_cues():
    from cricket_media.video.render import _read_srt_cues

    cues = _read_srt_cues(
        "1\n00:00:00,000 --> 00:00:01,250\nयह पहला कैप्शन है।\n\n"
        "2\n00:00:01,250 --> 00:00:02,500\nयह दूसरा कैप्शन है।"
    )
    assert cues == [
        (0.0, 1.25, "यह पहला कैप्शन है।"),
        (1.25, 2.5, "यह दूसरा कैप्शन है।"),
    ]
