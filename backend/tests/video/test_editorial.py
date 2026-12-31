import pytest

from cricket_media.video.editorial import HOOK_PATTERNS, build_hook, build_skill_trace, humanize_copy


def test_hook_selection_is_deterministic_and_uses_eight_patterns():
    kwargs = dict(title="India scored 240 against Australia", team="India", opponent="Australia", runs=240, wickets=4)
    first = build_hook(**kwargs)
    assert first == build_hook(**kwargs)
    assert first.eyebrow in {item[0] for item in HOOK_PATTERNS}
    assert len(HOOK_PATTERNS) == 8


def test_skill_trace_requires_sources_and_scene_diversity():
    trace = build_skill_trace(
        evidence_kind="historical",
        source_urls=("https://cricsheet.org/",),
        scene_types=("scoreboard", "field", "timeline", "stadium"),
    )
    assert len(trace["stages"]) == 7
    with pytest.raises(ValueError, match="HTTPS evidence"):
        build_skill_trace(evidence_kind="historical", source_urls=(), scene_types=("scoreboard",))
    with pytest.raises(ValueError, match="repeated scene"):
        build_skill_trace(
            evidence_kind="historical",
            source_urls=("https://cricsheet.org/",),
            scene_types=("scoreboard", "scoreboard", "scoreboard", "field"),
        )


def test_humanizer_preserves_facts_and_cleans_spacing():
    assert humanize_copy("  240   runs  ! ") == "240 runs!"
