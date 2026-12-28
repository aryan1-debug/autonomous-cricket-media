import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image

from cricket_media.video.render import VideoCard, render_thumbnail, render_video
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

    hook = "Cricket fans, is story ko miss mat karna!"
    if evidence_kind == "historical":
        context = "Yeh historical match data par based hai, live score nahi."
        caveat = "Yeh archive ke andar ka data point hai, all-time world record ka claim nahi."
    else:
        context = f"Research lead: {category}. Is headline ko sources ke context mein samjho."
        caveat = "Yeh news lead hai, independently verified final claim nahi. Publish se pehle fact-check zaroori hai."

    entity_line = ", ".join(str(item) for item in entities[:5]) or "Cricket"
    narration_parts = [
        hook,
        title,
        f"Is story ka cricket context hai: {entity_line}.",
        context,
        caveat,
        "Source links description aur research notes mein diye gaye hain. Cricket ko samjho, sirf scroll mat karo!",
    ]
    narration = " ".join(narration_parts)

    cards = (
        VideoCard("CRICKET STORY", "Ek kahani, jo aapko jaan-ni chahiye", hook, "Cricket Media | Research-led"),
        VideoCard("THE TOPIC", title, f"Category: {category.title()}", "Topic selected from stored research"),
        VideoCard("THE CONTEXT", entity_line, context, "Context is limited to available evidence"),
        VideoCard("FACT CHECK", "Claim ko verify karna zaroori hai", caveat, evidence_note[:180] or "No additional evidence note supplied"),
        VideoCard("SOURCES MATTER", "Research first. Hype later.", f"{len(source_urls)} source link(s) attached to this video package.", "Check the source notes before publishing"),
    )
    return ShortPackage(title, narration, cards, source_urls, evidence_kind)


def write_package_files(package: ShortPackage, output_dir: str | Path) -> dict[str, Path]:
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    script_path = destination / "script.md"
    subtitle_path = destination / "subtitles.srt"
    sources_path = destination / "sources.txt"

    script_lines = [
        f"# {package.title}",
        "",
        f"**Evidence type:** {package.evidence_kind}",
        "",
        "## Hinglish voiceover",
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
    subtitle_path.write_text(_to_srt(package.narration), encoding="utf-8")
    source_lines = list(package.source_urls)
    if package.evidence_kind == "historical":
        source_lines.extend(["", CRICSHEET_ATTRIBUTION])
    sources_path.write_text("\n".join(source_lines) + "\n", encoding="utf-8")
    return {"script": script_path, "subtitles": subtitle_path, "sources": sources_path}


def produce_short(
    row: Any,
    output_dir: str | Path,
    *,
    voice: str = "en-in",
) -> dict[str, Path]:
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    package = package_opportunity(row)
    paths = write_package_files(package, destination)
    audio_path = synthesize_voiceover(package.narration, destination / "voiceover.wav", voice=voice)
    thumbnail_path = render_thumbnail(package.cards[0], destination / "thumbnail.jpg")
    video_path = render_video(
        package.cards,
        destination / "cricket-short.mp4",
        width=1080,
        height=1920,
        fps=24,
        seconds_per_card=8,
        audio_path=audio_path,
    )
    with Image.open(thumbnail_path) as image:
        if image.size != (1280, 720):
            raise RuntimeError("Thumbnail dimensions failed validation.")
    paths.update({
        "audio": audio_path,
        "thumbnail": thumbnail_path,
        "video": video_path,
    })
    return paths


def _to_srt(text: str) -> str:
    words = text.split()
    chunks = [" ".join(words[index:index + 8]) for index in range(0, len(words), 8)]
    lines = []
    for index, chunk in enumerate(chunks):
        start = index * 3
        end = start + 3
        lines.extend([
            str(index + 1),
            f"{_timestamp(start)} --> {_timestamp(end)}",
            chunk,
            "",
        ])
    return "\n".join(lines)


def _timestamp(seconds: int) -> str:
    hours, remainder = divmod(seconds, 3600)
    minutes, whole_seconds = divmod(remainder, 60)
    return f"{hours:02}:{minutes:02}:{whole_seconds:02},000"
