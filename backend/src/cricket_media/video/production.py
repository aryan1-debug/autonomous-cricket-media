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
from cricket_media.video.editorial import build_hook, build_skill_trace, humanize_copy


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
    render_props: dict[str, Any]


def package_opportunity(row: Any) -> ShortPackage:
    """Build a fast, hook-first cricket Short from source-backed match facts."""
    title = str(row["title"]).strip()
    if not title:
        raise ValueError("Research opportunity has no title.")

    evidence_kind = str(row["evidence_kind"])
    category = str(row["category"]).replace("_", " ")
    evidence_note = str(row["evidence_note"] or "").strip()
    render_props: dict[str, Any] = {
        "title": title, "team": "Cricket", "opponent": "Story",
        "runs": 0, "wickets": 0, "balls": 0,
        "matchDate": "Cricket archive", "format": category,
    }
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
            balls = int(score_components.get("balls_faced", 0))
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            raise ValueError("Historical opportunity is missing its wickets evidence.") from exc
        format_label = {
            "MDM": "multi-day",
            "ODM": "one-day",
            "T20": "T20",
            "TEST": "Test",
            "ODI": "ODI",
        }.get(match_type, match_type)
        title = f"{team} vs {opponent}: {runs} runs ka scoreboard shock!"
        render_props = {
            "title": title, "team": team, "opponent": opponent,
            "runs": runs, "wickets": wickets, "balls": balls,
            "matchDate": match_date, "format": format_label,
        }
        spoken_team = _team_name_hindi(team)
        spoken_opponent = _team_name_hindi(opponent)
        spoken_runs = _devanagari_number(runs)
        spoken_wickets = _devanagari_number(wickets)
        spoken_format = {
            "multi-day": "मल्टी-डे",
            "one-day": "वनडे",
            "T20": "टी-२०",
            "ODI": "वनडे",
            "Test": "टेस्ट",
        }.get(format_label, format_label)
        hook = build_hook(title=title, team=team, opponent=opponent, runs=runs, wickets=wickets)
        narration = humanize_copy(
            f"{hook.eyebrow} {spoken_runs} रन! ये स्कोर बनाया {spoken_team} ने, "
            f"{spoken_opponent} के खिलाफ। और कहानी यहीं खत्म नहीं होती। "
            f"इस {spoken_format} पारी में टीम ने {spoken_runs} रन बनाए, "
            f"जबकि {spoken_wickets} विकेट गिरे। "
            f"अब ज़रा स्कोरबोर्ड को ध्यान से देखो—रन बताते हैं टीम कितना स्कोर कर पाई, "
            f"और विकेट बताते हैं पारी में कितने बल्लेबाज़ आउट हुए। "
            f"{spoken_team} का {spoken_runs} रन वाला ये स्कोर क्रिकेट के उन नंबरों में से है "
            f"जिन्हें सिर्फ देखकर नहीं, समझकर मज़ा आता है। "
            f"ऐसे ही क्रिकेट के छिपे हुए stats और दमदार कहानियों के लिए अभी follow करो!"
        )
        score_label = f"{_devanagari_number(runs)}/{_devanagari_number(wickets)}"
        cards = (
            VideoCard(hook.eyebrow, hook.title, hook.body, hook.footer, "scoreboard", str(runs)),
            VideoCard("KAUN THA SAAMNE?", f"{team} vs {opponent}", "Is match-up mein bana ye bada score", f"{format_label.upper()} • {match_date}", "field"),
            VideoCard("SCOREBOARD SHOCK", f"{runs} RUNS", "Ek innings ka massive total", "THE BIG NUMBER", "scoreboard", str(runs)),
            VideoCard("LEKIN EK AUR TWIST…", f"{wickets} WICKETS DOWN", "Runs ke saath wickets bhi matter karte hain", "MATCH BREAKDOWN", "stadium", str(wickets)),
            VideoCard("GAME KO DECODE KARO", "RUNS + WICKETS", "Score ko context ke saath samjho", "CRICKET, BEYOND THE SCORE", "timeline"),
            VideoCard("NEXT STORY MISS MAT KARNA", "CRICKET IS MORE THAN A SCORE!", "Aise hidden cricket angles ke liye follow karo", "FOLLOW FOR MORE", "stadium"),
        )
    else:
        hook = "Cricket fans, ek second—ye story dekho!"
        narration = (
            f"Cricket ki duniya mein {category} se judi ek interesting story saamne aayi hai. "
            "Iske peeche ke numbers aur context ko samajhna zaroori hai. "
            "Aise hi cricket stories aur smart breakdowns ke liye follow karo!"
        )
        title = f"Cricket story: {category.title()}"
        cards = (
            VideoCard("STOP SCROLLING", "CRICKET FANS!", hook, "CRICKET STORY", "stadium"),
            VideoCard("THE BIG PICTURE", category.title(), entity_line, "CRICKET BREAKDOWN", "field"),
            VideoCard("MORE CRICKET", "MORE THAN JUST SCORES", "Stories, stats aur smart analysis.", "FOLLOW FOR MORE", "timeline"),
        )

    trace = build_skill_trace(evidence_kind=evidence_kind, source_urls=source_urls, scene_types=tuple(card.visual_type for card in cards))
    return ShortPackage(title, narration, cards, source_urls, evidence_kind, render_props)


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
        "## Voiceover",
        "",
        package.narration,
        "",
        "## Source URLs",
        "",
        *[f"- {url}" for url in package.source_urls],
    ]
    if package.evidence_kind == "historical":
        script_lines.extend(["", "## Dataset attribution", "", CRICSHEET_ATTRIBUTION])
    script_path.write_text("\n".join(script_lines) + "\n", encoding="utf-8")

    subtitle_duration = audio_duration_seconds or max(1.0, len(package.narration.split()) / 2.5)
    subtitle_path.write_text(_to_srt(package.narration, subtitle_duration), encoding="utf-8")
    source_lines = list(package.source_urls)
    if package.evidence_kind == "historical":
        source_lines.extend(["", CRICSHEET_ATTRIBUTION])
    engine_path = destination / "voiceover.engine.txt"
    if not engine_path.is_file():
        engine_path.write_text("Provider not recorded.\n", encoding="utf-8")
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
        + "\n".join(package.source_urls)
    )
    if package.evidence_kind == "historical":
        description += "\n\n" + CRICSHEET_ATTRIBUTION
    metadata = {
        "title": package.title[:100],
        "description": description[:5000],
        "tags": ["cricket", "cricket stats", "cricket facts", "India cricket", "cricket shorts"],
        "hashtags": ["#Cricket", "#CricketFacts", "#CricketShorts"],
        "category_id": "17",
        "privacy_status": "private",
        "evidence_kind": package.evidence_kind,
        "render_props": {
            **package.render_props,
            "durationSeconds": round(subtitle_duration, 2),
            "images": [f"short-assets/{asset.path.name}" for asset in visual_assets],
        },
        "voiceover_engine": voice_engine,
        "source_urls": list(package.source_urls),
        "editorial_skill_trace": build_skill_trace(evidence_kind=package.evidence_kind, source_urls=package.source_urls, scene_types=tuple(card.visual_type for card in package.cards)),
        "visual_assets": [
            {"title": asset.title, "license": asset.license_name, "artist": asset.artist, "url": asset.source_url}
            for asset in visual_assets
        ],
    }
    metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    render_props_path = destination / "render-props.json"
    render_props_path.write_text(json.dumps(metadata["render_props"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {
        "script": script_path,
        "subtitles": subtitle_path,
        "sources": sources_path,
        "metadata": metadata_path,
        "render_props": render_props_path,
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
    visual_assets = tuple(fetch_cricket_visuals(destination / "assets", topic=package.title))
    if os.environ.get("REQUIRE_CRICKET_PHOTOS", "").lower() in {"1", "true", "yes"} and not visual_assets:
        raise RuntimeError("No reusable cricket photos were fetched; refusing to render a graphics-only Short.")
    if visual_assets:
        cards = tuple(
            replace(card, image_path=str(visual_assets[index % len(visual_assets)].path))
            for index, card in enumerate(package.cards)
        )
        package = replace(package, cards=cards)
    audio_path = synthesize_voiceover(package.narration, destination / "voiceover.wav", voice=voice)
    with wave.open(str(audio_path), "rb") as audio_file:
        audio_duration = audio_file.getnframes() / audio_file.getframerate()
    paths = write_package_files(package, destination, audio_duration_seconds=audio_duration, visual_assets=visual_assets)
    thumbnail_path = render_thumbnail(package.cards[0], destination / "thumbnail.jpg")
    seconds_per_card = max(2.2, audio_duration / len(package.cards))
    total_duration = len(package.cards) * seconds_per_card
    video_path = render_video(
        package.cards,
        destination / "cricket-short.mp4",
        width=1080,
        height=1920,
        fps=60,
        seconds_per_card=seconds_per_card,
        audio_path=audio_path,
    )
    burn_in_subtitles(video_path, paths["subtitles"], duration_seconds=total_duration)
    finish_video(
        video_path,
        duration_seconds=total_duration,
        music_path=music_path,
        fps=60,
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
    try:
        from indic_transliteration import sanscript
        from indic_transliteration.sanscript import transliterate
        caption_text = transliterate(text, sanscript.DEVANAGARI, sanscript.ITRANS)
    except ImportError as exc:
        raise RuntimeError("Hinglish captions require indic-transliteration; install project dependencies.") from exc
    # ITRANS uses a few scholarly markers; normalize them to readable Roman Hinglish.
    caption_text = caption_text.replace("~N", "n").replace(".n", "n").replace(".m", "m").replace("RRi", "ri").replace("R^i", "ri")
    words = caption_text.split()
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


def romanize_srt_file(path: str | Path) -> Path:
    """Convert Devanagari subtitle text to Roman Hinglish while preserving SRT timing."""
    subtitle_path = Path(path)
    if not subtitle_path.is_file():
        raise FileNotFoundError(subtitle_path)
    from indic_transliteration import sanscript
    from indic_transliteration.sanscript import transliterate

    converted = []
    for line in subtitle_path.read_text(encoding="utf-8").splitlines():
        if re.search(r"[\u0900-\u097F]", line):
            line = transliterate(line, sanscript.DEVANAGARI, sanscript.ITRANS)
            line = line.replace("~N", "n").replace(".n", "n").replace(".m", "m").replace("RRi", "ri").replace("R^i", "ri")
        converted.append(line)
    subtitle_path.write_text("\n".join(converted) + "\n", encoding="utf-8")
    return subtitle_path
