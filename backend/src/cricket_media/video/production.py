import os
import json
import re
import wave
import zipfile
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from PIL import Image

from cricket_media.video.cinematic import finish_video
from cricket_media.video.render import VideoCard, burn_in_subtitles, render_thumbnail, render_video
from cricket_media.video.media_assets import VisualAsset, fetch_cricket_visuals
from cricket_media.video.voice import synthesize_voiceover


CRICSHEET_ATTRIBUTION = (
    "Data: Cricsheet.org. Match data licensed under the Open Data Commons "
    "Attribution License (ODC-BY 1.0): "
    "https://opendatacommons.org/licenses/by/1-0/"
)


@dataclass(frozen=True)
class ShortPackage:
    title: str
    narration: str
    cards: tuple[VideoCard, ...]
    source_urls: tuple[str, ...]
    evidence_kind: str


def package_opportunity(row: Any) -> ShortPackage:
    """Turn one stored research lead into a cautious, source-attributed short."""
    title = str(row["title"]).strip()
    if not title:
        raise ValueError("Research opportunity has no title.")

    evidence_kind = str(row["evidence_kind"])
    category = str(row["category"]).replace("_", " ")
    evidence_note = str(row["evidence_note"] or "").strip()
    entities = json.loads(row["entities_json"])
    source_urls = tuple(json.loads(row["source_urls_json"]))

    if not source_urls or not all(url.startswith("https://") for url in source_urls):
        raise ValueError("A video requires at least one HTTPS source URL.")

    entity_line = ", ".join(str(item) for item in entities[:5]) or "Cricket"
    if evidence_kind == "historical":
        match_details = re.fullmatch(
            r"Historical (?P<match_type>.+?) innings: (?P<team>.+?) scored "
            r"(?P<runs>\d+) against (?P<opponent>.+)",
            title,
        )
        if match_details is None:
            raise ValueError("Historical opportunity title does not contain a supported match summary.")
        team = match_details.group("team")
        opponent = match_details.group("opponent")
        runs = int(match_details.group("runs"))
        match_type = match_details.group("match_type").upper()
        date_match = re.search(r"match date (\d{4}-\d{2}-\d{2})", evidence_note)
        if date_match is None:
            raise ValueError("Historical opportunity is missing its match date evidence.")
        match_date = date_match.group(1)
        try:
            score_components = json.loads(row["score_components_json"])
            wickets = int(score_components["wickets_lost"])
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            raise ValueError("Historical opportunity is missing its wickets evidence.") from exc
        format_label = {
            "MDM": "multi-day",
            "ODM": "one-day",
            "T20": "T20",
            "TEST": "Test",
            "ODI": "ODI",
        }.get(match_type, match_type)
        title = f"{team} scored {runs} runs in a {format_label} innings vs {opponent}"
        hook = f"{runs} runs in one innings! Yeh score kis team ne banaya?"
        context = (
            f"Cricsheet archive ke mutabik, {match_date} ko {team} ne {runs} runs banaye "
            f"aur {wickets} wickets lose kiye. Yeh historical data hai, live score nahi."
        )
        caveat = "Yeh archive ka historical data point hai, all-time world record ka claim nahi."
        detail_line = f"{format_label.upper()} | {match_date} | {runs}/{wickets}"
    else:
        # Turn the actual current headline into the story; never replace it with generic filler.
        hook = title
        entity_context = ", ".join(str(item) for item in entities[:4]) or "cricket"
        context = (
            f"Latest update: {title}. Is story mein {entity_context} ka context important hai. "
            f"{evidence_note}"
        )
        caveat = (
            "Yeh source-backed news lead hai, final independent fact-check nahi. "
            "Score, selection ya injury details ko publish se pehle original source par verify karein."
        )
        detail_line = f"{category.title()} | {len(source_urls)} source(s) | latest update"

    if evidence_kind == "historical":
        spoken_team = _team_name_hindi(team)
        spoken_opponent = _team_name_hindi(opponent)
        spoken_runs = _devanagari_number(runs)
        spoken_wickets = _devanagari_number(wickets)
        spoken_date = _hindi_date(match_date)
        spoken_format = {
            "multi-day": "मल्टी-डे",
            "one-day": "वनडे",
            "T20": "टी-२०",
            "ODI": "वनडे",
            "Test": "टेस्ट",
        }.get(format_label, format_label)
        narration = (
            f"ज़रा सोचिए, एक पारी में {spoken_runs} रन! "
            f"{spoken_team} ने {spoken_opponent} के खिलाफ यह स्कोर बनाया। "
            f"क्रिकशीट के ऐतिहासिक रिकॉर्ड के मुताबिक, {spoken_date} को इस "
            f"{spoken_format} मैच में टीम ने {spoken_runs} रन बनाए और "
            f"{spoken_wickets} विकेट गंवाए। "
            "ध्यान रहे, यह ऐतिहासिक डेटा है, लाइव स्कोर नहीं। "
            "इसे विश्व रिकॉर्ड समझना सही नहीं होगा। "
            "ऐसे ही क्रिकेट के आंकड़ों को आसान भाषा में समझने के लिए जुड़े रहिए।"
        )
    else:
        spoken_entities = ", ".join(_team_name_hindi(str(item)) for item in entities[:4])
        narration = (
            "क्रिकेट की सबसे नई अपडेट पर नज़र डालते हैं। "
            f"खबर है: {title}. "
            f"इस स्टोरी से जुड़े नाम हैं: {spoken_entities or 'क्रिकेट जगत'}. "
            "हमने इस अपडेट के साथ उपलब्ध सोर्स और उसका संदर्भ भी जोड़ा है। "
            "ध्यान रहे, यह शुरुआती source-based report है; वीडियो पोस्ट करने से पहले "
            "मैच का आधिकारिक स्कोर और पूरी खबर एक बार ज़रूर verify करें।"
        )

    cards = (
        VideoCard("CRICKET STORY", title, hook, "Cricket Media | Research-led", "stadium"),
        VideoCard("THE SCORE / KEY UPDATE", detail_line, entity_line, "Source-backed cricket update", "scoreboard", f"{_devanagari_number(runs)}/{_devanagari_number(wickets)}" if evidence_kind == "historical" else "LATEST"),
        VideoCard("FIELD VIEW", "A match is more than a number", "Understand the game behind the score.", "Cricket data visualisation", "field"),
        VideoCard("EVIDENCE CHECK", "SOURCE / SCORE / CONTEXT", caveat, "Research flow • not a performance ranking", "timeline"),
        VideoCard("DATA SOURCE", "Cricsheet.org", f"{len(source_urls)} source link(s) attached.", "ODC-BY 1.0 attribution included in source notes", "stadium"),
    )
    return ShortPackage(title, narration, cards, source_urls, evidence_kind)


def write_package_files(
    package: ShortPackage,
    output_dir: str | Path,
    *,
    audio_duration_seconds: float | None = None,
    visual_assets: tuple[VisualAsset, ...] = (),
) -> dict[str, Path]:
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    script_path = destination / "script.md"
    subtitle_path = destination / "subtitles.srt"
    sources_path = destination / "sources.txt"
    metadata_path = destination / "metadata.json"

    script_lines = [
        f"# {package.title}",
        "",
        f"**Evidence type:** {package.evidence_kind}",
        "",
        "## Hindi voiceover",
        "",
        package.narration,
        "",
        "## Source URLs",
        "",
        *[f"- {url}" for url in package.source_urls],
        "",
        "Note: RSS headlines are leads, not fact-checked claims. Historical archive data is not live data.",
    ]
    if package.evidence_kind == "historical":
        script_lines.extend(["", "## Dataset attribution", "", CRICSHEET_ATTRIBUTION])
    script_path.write_text("\n".join(script_lines), encoding="utf-8")

    subtitle_duration = audio_duration_seconds or max(1.0, len(package.narration.split()) / 2.5)
    subtitle_path.write_text(_to_srt(package.narration, subtitle_duration), encoding="utf-8")
    source_lines = list(package.source_urls)
    if package.evidence_kind == "historical":
        source_lines.extend(["", CRICSHEET_ATTRIBUTION])
    engine_path = destination / "voiceover.engine.txt"
    if not engine_path.is_file():
        engine_path.write_text("Provider not recorded.\\n", encoding="utf-8")
    voice_engine = engine_path.read_text(encoding="utf-8").strip()
    source_lines.extend(["", "VOICEOVER ENGINE", voice_engine])
    if visual_assets:
        source_lines.extend(["", "VISUAL ASSET CREDITS (Wikimedia Commons)"])
        for asset in visual_assets:
            source_lines.append(
                f"{asset.title} | {asset.license_name} | {asset.artist} | {asset.source_url}"
            )
    sources_path.write_text("\n".join(source_lines) + "\n", encoding="utf-8")

    description = (
        f"{package.title}\n\n{package.narration}\n\n"
        "Sources and evidence notes are included in the downloadable package. "
        "Historical archive data is not live data and is not an all-time record claim. "
        "Verify all claims and rights before publishing.\n\n"
        + "\n".join(package.source_urls)
    )
    if package.evidence_kind == "historical":
        description += "\n\n" + CRICSHEET_ATTRIBUTION
    metadata = {
        "title": package.title[:100],
        "description": description[:5000],
        "tags": ["cricket", "cricket stats", "cricket history", "cricket facts", "India cricket"],
        "hashtags": ["#Cricket", "#CricketFacts", "#CricketShorts"],
        "category_id": "17",
        "privacy_status": "private",
        "evidence_kind": package.evidence_kind,
        "voiceover_engine": voice_engine,
        "source_urls": list(package.source_urls),
        "visual_assets": [
            {"title": asset.title, "license": asset.license_name, "artist": asset.artist, "url": asset.source_url}
            for asset in visual_assets
        ],
        "disclosure": "Historical archive data; not live score or verified all-time record.",
    }
    metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {
        "script": script_path,
        "subtitles": subtitle_path,
        "sources": sources_path,
        "metadata": metadata_path,
        "voice_engine": engine_path,
    }

def produce_short(
    row: Any,
    output_dir: str | Path,
    *,
    voice: str = "hi",
    music_path: str | Path | None = None,
) -> dict[str, Path]:
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    package = package_opportunity(row)
    visual_assets = tuple(fetch_cricket_visuals(destination / "assets"))
    if os.environ.get("REQUIRE_CRICKET_PHOTOS", "").lower() in {"1", "true", "yes"} and not visual_assets:
        raise RuntimeError("No reusable cricket photos were fetched; refusing to render a graphics-only Short.")
    if visual_assets:
        selected = [
            visual_assets[0],
            visual_assets[min(1, len(visual_assets) - 1)],
            visual_assets[min(1, len(visual_assets) - 1)],
            visual_assets[min(2, len(visual_assets) - 1)],
            visual_assets[0],
        ]
        cards = tuple(
            replace(card, image_path=str(asset.path))
            for card, asset in zip(package.cards, selected)
        )
        package = replace(package, cards=cards)
    audio_path = synthesize_voiceover(package.narration, destination / "voiceover.wav", voice=voice)
    with wave.open(str(audio_path), "rb") as audio_file:
        audio_duration = audio_file.getnframes() / audio_file.getframerate()
    paths = write_package_files(package, destination, audio_duration_seconds=audio_duration, visual_assets=visual_assets)
    thumbnail_path = render_thumbnail(package.cards[0], destination / "thumbnail.jpg")
    seconds_per_card = max(1.5, audio_duration / len(package.cards))
    total_duration = len(package.cards) * seconds_per_card
    video_path = render_video(
        package.cards,
        destination / "cricket-short.mp4",
        width=1080,
        height=1920,
        fps=24,
        seconds_per_card=seconds_per_card,
        audio_path=audio_path,
    )
    burn_in_subtitles(video_path, paths["subtitles"], duration_seconds=total_duration)
    finish_video(
        video_path,
        duration_seconds=total_duration,
        music_path=music_path,
    )
    with Image.open(thumbnail_path) as image:
        if image.size != (1280, 720):
            raise RuntimeError("Thumbnail dimensions failed validation.")
    paths.update({
        "audio": audio_path,
        "thumbnail": thumbnail_path,
        "video": video_path,
    })
    archive_path = destination / "review-package.zip"
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in paths.values():
            archive.write(path, arcname=path.name)
        for asset in visual_assets:
            archive.write(asset.path, arcname=f"assets/{asset.path.name}")
    paths["review_package"] = archive_path
    return paths


def _to_srt(text: str, duration_seconds: float) -> str:
    words = text.split()
    chunks = [" ".join(words[index:index + 5]) for index in range(0, len(words), 5)]
    if not chunks:
        return ""
    weights = [max(1, len(chunk)) for chunk in chunks]
    total_weight = sum(weights)
    cursor = 0.0
    lines = []
    for index, (chunk, weight) in enumerate(zip(chunks, weights)):
        start = cursor
        cursor += duration_seconds * weight / total_weight
        end = min(duration_seconds, cursor)
        lines.extend([
            str(index + 1),
            f"{_timestamp(start)} --> {_timestamp(end)}",
            chunk,
            "",
        ])
    return "\n".join(lines)


def _timestamp(seconds: float) -> str:
    milliseconds = max(0, round(seconds * 1000))
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    whole_seconds, millis = divmod(remainder, 1000)
    return f"{hours:02}:{minutes:02}:{whole_seconds:02},{millis:03}"



def _devanagari_number(value: int) -> str:
    return str(value).translate(str.maketrans("0123456789", "०१२३४५६७८९"))


def _hindi_date(value: str) -> str:
    from datetime import date
    parsed = date.fromisoformat(value)
    months = ("जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर")
    return f"{_devanagari_number(parsed.day)} {months[parsed.month - 1]} {_devanagari_number(parsed.year)}"


def _team_name_hindi(value: str) -> str:
    known = {
        "India": "भारत", "Australia": "ऑस्ट्रेलिया", "England": "इंग्लैंड",
        "Pakistan": "पाकिस्तान", "South Africa": "दक्षिण अफ्रीका",
        "New Zealand": "न्यूज़ीलैंड", "Sri Lanka": "श्रीलंका",
        "Bangladesh": "बांग्लादेश", "West Indies": "वेस्ट इंडीज",
        "Afghanistan": "अफ़ग़ानिस्तान", "Zimbabwe": "ज़िम्बाब्वे",
        "Ireland": "आयरलैंड", "Netherlands": "नीदरलैंड",
        "Central Stags": "सेंट्रल स्टैग्स", "Otago Volts": "ओटागो वोल्ट्स",
        "Auckland Aces": "ऑकलैंड एसेस", "Canterbury": "कैंटरबरी",
        "Wellington": "वेलिंगटन", "Northern Districts": "नॉर्दर्न डिस्ट्रिक्ट्स",
        "Chennai Super Kings": "चेन्नई सुपर किंग्स",
        "Mumbai Indians": "मुंबई इंडियंस",
        "Royal Challengers Bengaluru": "रॉयल चैलेंजर्स बेंगलुरु",
    }
    return known.get(value, value)
