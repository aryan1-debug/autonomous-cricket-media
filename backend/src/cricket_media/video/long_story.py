from __future__ import annotations

import json
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from cricket_media.video.render import VideoCard, render_thumbnail, render_video
from cricket_media.video.media_assets import fetch_cricket_visuals
from cricket_media.video.voice import synthesize_voiceover
from cricket_media.video.editorial import build_skill_trace, humanize_copy


@dataclass(frozen=True)
class LongStoryPackage:
    title: str
    narration: str
    cards: tuple[VideoCard, ...]
    source_urls: tuple[str, ...]
    render_props: dict[str, Any]


def build_long_story(row: Any) -> LongStoryPackage:
    """Build a cautious, animated Hindi cricket documentary from verified innings fields."""
    evidence_kind = str(row["evidence_kind"])
    if evidence_kind != "historical":
        raise ValueError("Long-form story production currently requires a historical Cricsheet innings.")
    title = str(row["title"]).strip()
    import re
    match = re.fullmatch(
        r"Historical (?P<match_type>.+?) innings: (?P<team>.+?) scored "
        r"(?P<runs>\d+) against (?P<opponent>.+)",
        title,
    )
    if match is None:
        raise ValueError("Historical opportunity title is not in the supported innings format.")
    team, opponent = match.group("team"), match.group("opponent")
    runs, match_type = int(match.group("runs")), match.group("match_type").upper()
    evidence_note = str(row["evidence_note"] or "")
    date_match = re.search(r"match date (\d{4}-\d{2}-\d{2})", evidence_note)
    if date_match is None:
        raise ValueError("Historical innings is missing its match date.")
    match_date = date_match.group(1)
    try:
        score = json.loads(row["score_components_json"])
        wickets = int(score["wickets_lost"])
        balls = int(score.get("balls_faced", 0))
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise ValueError("Historical innings is missing score components.") from exc
    source_urls = tuple(json.loads(row["source_urls_json"]))
    if not source_urls or not all(url.startswith("https://") for url in source_urls):
        raise ValueError("Long-form video requires at least one HTTPS evidence source.")
    format_name = {"T20": "टी-२०", "ODI": "वनडे", "TEST": "टेस्ट", "ODM": "वनडे", "MDM": "मल्टी-डे"}.get(match_type, match_type)
    overs_note = f"रिकॉर्ड में {balls} गेंदों का डेटा उपलब्ध है।" if balls else "इस रिकॉर्ड में गेंदों की पूरी संख्या उपलब्ध नहीं है।"
    overs_display = f"{balls // 6}.{balls % 6}" if balls else "not available"
    run_rate = f"{runs / (balls / 6):.2f}" if balls else "not available"
    narration = humanize_copy((
        f"Scoreboard par {runs} run likhe hain. Lekin cricket mein ek bada number dekhkar turant faisla nahi karte. Pehle poori innings ko samajhte hain. "
        f"{match_date} ko {team} aur {opponent} ke match record mein ye innings darj hui. Format tha {format_name}. "
        f"Team ne {runs} run banaye aur {wickets} wickets lose kiye. Ye hamari story ka starting point hai — final conclusion nahi. "
        f"Ab pace samjho. Cricsheet record mein {balls} legal balls hain, yaani {overs_display} overs. Is hisaab se scoring rate {run_rate} runs per over banta hai. "
        "Run rate humein batata hai ki available legal balls ke muqable team ne kitni tezi se score banaya. "
        f"Ab wickets ki taraf aate hain. {wickets} wickets girne ka matlab hai ki innings mein itne batters out hue. "
        "Score aur wickets ko saath padhna zaroori hai: same total, alag wicket count ke saath, alag kahani bata sakta hai. "
        f"Is record se hum team, opposition, format, date, runs, wickets aur legal balls verify kar sakte hain. "
        "Lekin ek important baat: sirf innings summary se hum kisi batter ka individual score, partnership, turning point ya match ka result claim nahi karenge. "
        "Uske liye ball-by-ball aur full scorecard evidence chahiye. Cricket analysis mein excitement zaroori hai, lekin facts usse bhi zyada zaroori hain. "
        f"Toh aaj ka takeaway simple hai: {team} ki {opponent} ke khilaaf ye innings {runs} runs ki thi, {wickets} wickets gire, aur recorded pace {run_rate} runs per over tha. "
        "Scoreboard ko sirf padho mat — uske peeche ka data bhi samjho. Aisi evidence-based cricket stories ke liye channel subscribe karo."
    ))
    cards = (
        VideoCard("CRICKET DOCUMENTARY", "एक स्कोर… एक कहानी", f"{team} बनाम {opponent}", "THE CRICKET ARCHIVE", "stadium"),
        VideoCard("THE SETTING", "मैच का संदर्भ", f"{match_date} • {format_name}", "SOURCE: CRICSHEET", "timeline"),
        VideoCard("THE BIG NUMBER", f"{runs} रन", "एक पारी का कुल स्कोर", "INNINGS SCORE", "scoreboard", str(runs)),
        VideoCard("THE OPPOSITION", opponent, f"{team} के खिलाफ दर्ज पारी", "MATCH CONTEXT", "field"),
        VideoCard("THE FORMAT", format_name, "फॉर्मेट बदलता है पारी को समझने का तरीका", "FORMAT MATTERS", "timeline"),
        VideoCard("WICKETS", f"{wickets} विकेट", "स्कोर के साथ विकेट भी पढ़िए", "WICKETS LOST", "scoreboard", str(wickets)),
        VideoCard("READ THE SCORE", "रन अकेले पूरी कहानी नहीं", "स्कोर + विकेट + फॉर्मेट + तारीख", "DATA CONTEXT", "field"),
        VideoCard("THE DATA", "रिकॉर्ड क्या बताता है?", f"{runs} रन • {wickets} विकेट", "VERIFIED FIELDS ONLY", "scoreboard", f"{runs}/{wickets}"),
        VideoCard("WHAT WE KNOW", "पारी का दर्ज स्कोर", f"{team} ने {runs} रन बनाए", "HISTORICAL EVIDENCE", "stadium"),
        VideoCard("THE BIG PICTURE", "स्कोर को समझो", "रन और विकेट मिलकर पारी की तस्वीर दिखाते हैं", "CRICKET, DECODED", "field"),
        VideoCard("WHY CONTEXT MATTERS", "एक नंबर को संदर्भ चाहिए", "तारीख • विपक्ष • फॉर्मेट • विकेट", "CRICKET DATA STORY", "field"),
        VideoCard("THE TAKEAWAY", f"{runs}/{wickets}", f"{team} बनाम {opponent}", "HISTORICAL INNINGS", "scoreboard", f"{runs}/{wickets}"),
        VideoCard("YOUR TAKEAWAY", "NUMBERS TELL STORIES", "क्रिकेट को सिर्फ देखो नहीं, समझो भी", "FOLLOW FOR MORE", "timeline"),
        VideoCard("NEXT STORY", "क्रिकेट को डेटा से समझिए", "ऐसी और कहानियों के लिए जुड़े रहिए", "SUBSCRIBE", "stadium"),
    )
    build_skill_trace(evidence_kind=evidence_kind, source_urls=source_urls, scene_types=tuple(card.visual_type for card in cards))
    return LongStoryPackage(
        title=f"{team} की {opponent} के खिलाफ {runs} रन की पारी | Cricket Story",
        narration=narration,
        cards=cards,
        source_urls=source_urls,
        render_props={"title": f"{team} की {opponent} के खिलाफ {runs} रन की पारी | Cricket Story", "team": team, "opponent": opponent, "runs": runs, "wickets": wickets, "balls": balls, "matchDate": match_date, "format": format_name},
    )


def produce_long_story(row: Any, output_dir: str | Path, *, voice: str = "hi") -> dict[str, Path]:
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    package = build_long_story(row)
    visual_assets = tuple(fetch_cricket_visuals(destination / "assets", topic=package.title))
    audio_path = synthesize_voiceover(package.narration, destination / "voiceover.wav", voice=voice, speed=142)
    with wave.open(str(audio_path), "rb") as audio:
        duration = audio.getnframes() / audio.getframerate()
    if not 90 <= duration <= 300:
        raise RuntimeError(f"Long-form narration duration {duration:.1f}s is outside the 90–300 second quality window.")
    seconds_per_scene = duration / len(package.cards)
    video_path = render_video(
        package.cards,
        destination / "cricket-long.mp4",
        width=1920,
        height=1080,
        fps=30,
        seconds_per_card=seconds_per_scene,
        audio_path=audio_path,
    )
    thumbnail_path = render_thumbnail(package.cards[0], destination / "thumbnail.jpg")
    metadata = {
        "title": package.title[:100],
        "description": package.narration + "\n\nSources:\n" + "\n".join(package.source_urls),
        "tags": ["cricket", "cricket history", "cricket documentary", "cricket analysis", "cricket stats"],
        "category_id": "17",
        "privacy_status": "public",
        "evidence_kind": "historical",
        "source_urls": list(package.source_urls),
        "visual_style": "Remotion data-driven animated documentary with seven distinct chapters: animated score build, match-up, run-rate dial, wickets, field map and evidence close.",
        "render_props": {**package.render_props, "durationSeconds": round(duration, 2), "images": [f"long-assets/{asset.path.name}" for asset in visual_assets]},
        "visual_assets": [
            {"title": asset.title, "license": asset.license_name, "artist": asset.artist, "url": asset.source_url}
            for asset in visual_assets
        ],
        "editorial_skill_trace": build_skill_trace(evidence_kind="historical", source_urls=package.source_urls, scene_types=tuple(card.visual_type for card in package.cards)),
    }
    metadata_path = destination / "metadata.json"
    metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    render_props_path = destination / "render-props.json"
    render_props_path.write_text(json.dumps(metadata["render_props"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    script_path = destination / "script.md"
    script_path.write_text("# " + package.title + "\n\n" + package.narration + "\n\n## Sources\n" + "\n".join("- " + url for url in package.source_urls) + "\n", encoding="utf-8")
    return {"video": video_path, "audio": audio_path, "thumbnail": thumbnail_path, "metadata": metadata_path, "render_props": render_props_path, "script": script_path}
