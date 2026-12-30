from __future__ import annotations

import json
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from cricket_media.video.render import VideoCard, render_thumbnail, render_video
from cricket_media.video.voice import synthesize_voiceover


@dataclass(frozen=True)
class LongStoryPackage:
    title: str
    narration: str
    cards: tuple[VideoCard, ...]
    source_urls: tuple[str, ...]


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
    narration = (
        f"एक स्कोरबोर्ड… और उसके पीछे छिपी एक पूरी क्रिकेट कहानी। "
        f"{match_date} के ऐतिहासिक रिकॉर्ड में {team} की एक पारी दर्ज है, "
        f"जिसमें टीम ने {runs} रन बनाए और {wickets} विकेट गंवाए। "
        f"सामने थी {opponent}। यह {format_name} फॉर्मेट का रिकॉर्ड है। "
        f"लेकिन सिर्फ {runs} रन पढ़कर कहानी पूरी नहीं होती। पहले समझते हैं कि पारी का स्कोर हमें क्या बताता है। "
        f"क्रिकेट में रन, विकेट और उपलब्ध गेंदों का डेटा मिलकर पारी की तस्वीर बनाते हैं। "
        f"यहां दर्ज कुल स्कोर {runs} है। इसका मतलब है कि टीम ने अपनी पारी में इतने रन जोड़े; "
        f"यह अपने आप में किसी विश्व रिकॉर्ड या टूर्नामेंट जीत का दावा नहीं है। "
        f"अब नज़र डालिए विकेटों पर। {wickets} विकेट गिरने का अर्थ है कि पारी के दौरान टीम ने इतने बल्लेबाज़ खोए। "
        f"विकेटों की संख्या हमें बताती है कि स्कोर किस कीमत पर बना, लेकिन अकेले इससे यह तय नहीं होता कि पारी आसान थी या मुश्किल। "
        f"{overs_note} इसलिए हम गेंद-दर-गेंद की ऐसी कोई घटना नहीं गढ़ेंगे जो उपलब्ध रिकॉर्ड में मौजूद नहीं है। "
        f"इस कहानी का अगला हिस्सा है विपक्ष। {opponent} के खिलाफ बना यह स्कोर हमें दोनों टीमों के बीच दर्ज मुकाबले का संदर्भ देता है। "
        f"मैच का पूरा नतीजा, बल्लेबाज़ों के नाम या किसी खास ओवर का दावा करने के लिए अलग प्रमाण चाहिए। "
        f"डेटा स्टोरीटेलिंग का असली नियम यही है: जो रिकॉर्ड कहता है, वही बोलो; जो रिकॉर्ड नहीं बताता, उसे कहानी बनाकर मत बेचो। "
        f"तो इस पारी से हमारी सीख क्या है? एक स्कोर को समझने के लिए कुल रन के साथ विकेट, फॉर्मेट, तारीख और स्रोत देखना ज़रूरी है। "
        f"यही चार चीज़ें एक नंबर को संदर्भ देती हैं। "
        f"यह {team} की {opponent} के खिलाफ दर्ज {format_name} पारी थी—{runs} रन, {wickets} विकेट। "
        f"यह ऐतिहासिक डेटा है, लाइव स्कोर नहीं, और इसे अपने आप में विश्व रिकॉर्ड नहीं कहा जा सकता। "
        f"अगर आपको क्रिकेट के पीछे छिपे ऐसे आंकड़े और उनकी असली कहानी पसंद है, तो चैनल को सब्सक्राइब कीजिए।"
    )
    cards = (
        VideoCard("CRICKET DOCUMENTARY", "एक स्कोर… एक कहानी", f"{team} बनाम {opponent}", "HISTORICAL MATCH DATA", "stadium"),
        VideoCard("THE SETTING", "मैच का संदर्भ", f"{match_date} • {format_name}", "SOURCE: CRICSHEET", "timeline"),
        VideoCard("THE BIG NUMBER", f"{runs} रन", "एक पारी का कुल स्कोर", "INNINGS SCORE", "scoreboard", str(runs)),
        VideoCard("THE OPPOSITION", opponent, f"{team} के खिलाफ दर्ज पारी", "MATCH CONTEXT", "field"),
        VideoCard("THE FORMAT", format_name, "फॉर्मेट बदलता है पारी को समझने का तरीका", "FORMAT MATTERS", "timeline"),
        VideoCard("WICKETS", f"{wickets} विकेट", "स्कोर के साथ विकेट भी पढ़िए", "WICKETS LOST", "scoreboard", str(wickets)),
        VideoCard("READ THE SCORE", "रन अकेले पूरी कहानी नहीं", "स्कोर + विकेट + फॉर्मेट + तारीख", "DATA CONTEXT", "field"),
        VideoCard("THE DATA", "रिकॉर्ड क्या बताता है?", f"{runs} रन • {wickets} विकेट", "VERIFIED FIELDS ONLY", "scoreboard", f"{runs}/{wickets}"),
        VideoCard("WHAT WE KNOW", "पारी का दर्ज स्कोर", f"{team} ने {runs} रन बनाए", "HISTORICAL EVIDENCE", "stadium"),
        VideoCard("WHAT WE DON'T CLAIM", "कोई गढ़ी हुई घटना नहीं", "बिना प्रमाण बल्लेबाज़, ओवर या नतीजा नहीं बताएँगे", "FACT-CHECK FIRST", "timeline"),
        VideoCard("WHY CONTEXT MATTERS", "एक नंबर को संदर्भ चाहिए", "तारीख • विपक्ष • फॉर्मेट • विकेट", "CRICKET DATA STORY", "field"),
        VideoCard("THE TAKEAWAY", f"{runs}/{wickets}", f"{team} बनाम {opponent}", "HISTORICAL INNINGS", "scoreboard", f"{runs}/{wickets}"),
        VideoCard("FINAL CHECK", "ऐतिहासिक डेटा, लाइव स्कोर नहीं", "यह अपने आप में विश्व रिकॉर्ड का दावा नहीं है", "SOURCE-LED STORY", "timeline"),
        VideoCard("NEXT STORY", "क्रिकेट को डेटा से समझिए", "ऐसी और कहानियों के लिए जुड़े रहिए", "SUBSCRIBE", "stadium"),
    )
    return LongStoryPackage(
        title=f"{team} की {opponent} के खिलाफ {runs} रन की पारी | Cricket Story",
        narration=narration,
        cards=cards,
        source_urls=source_urls,
    )


def produce_long_story(row: Any, output_dir: str | Path, *, voice: str = "hi") -> dict[str, Path]:
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    package = build_long_story(row)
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
        "description": package.narration + "\n\nSources:\n" + "\n".join(package.source_urls) + "\n\nHistorical data, not live score. Verify claims before publication.",
        "tags": ["cricket", "cricket history", "cricket documentary", "cricket analysis", "cricket stats"],
        "category_id": "17",
        "privacy_status": "public",
        "evidence_kind": "historical",
        "source_urls": list(package.source_urls),
        "visual_style": "Original vector-style animated scenes; no raw photos or stock footage.",
    }
    metadata_path = destination / "metadata.json"
    metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    script_path = destination / "script.md"
    script_path.write_text("# " + package.title + "\n\n" + package.narration + "\n\n## Sources\n" + "\n".join("- " + url for url in package.source_urls) + "\n", encoding="utf-8")
    return {"video": video_path, "audio": audio_path, "thumbnail": thumbnail_path, "metadata": metadata_path, "script": script_path}
