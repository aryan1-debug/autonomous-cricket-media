import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont


FONT_PATH_CANDIDATES = {
    "latin": {
        False: (
            Path("/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
            Path("C:/Windows/Fonts/arial.ttf"),
            Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
        ),
        True: (
            Path("/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
            Path("C:/Windows/Fonts/arialbd.ttf"),
            Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
        ),
    },
    "devanagari": {
        False: (
            Path("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf"),
            Path("/usr/share/fonts/truetype/noto/NotoSansDevanagariUI-Regular.ttf"),
            Path("C:/Windows/Fonts/Nirmala.ttf"),
            Path("C:/Windows/Fonts/mangal.ttf"),
        ),
        True: (
            Path("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf"),
            Path("/usr/share/fonts/truetype/noto/NotoSansDevanagariUI-Bold.ttf"),
            Path("C:/Windows/Fonts/NirmalaB.ttf"),
            Path("C:/Windows/Fonts/mangal.ttf"),
        ),
    },
}


@dataclass(frozen=True)
class VideoCard:
    eyebrow: str
    title: str
    body: str
    footer: str = ""
    visual_type: str = "stadium"
    stat_value: str = ""
    image_path: str = ""


def render_video(
    cards: tuple[VideoCard, ...],
    output_path: str | Path,
    *,
    width: int = 1280,
    height: int = 720,
    fps: int = 24,
    seconds_per_card: float = 3,
    audio_path: str | Path | None = None,
) -> Path:
    if not cards:
        raise ValueError("At least one video card is required.")
    if len(cards) > 20:
        raise ValueError("A video may contain at most 20 cards.")
    if width < 320 or height < 180 or width > 1920 or height > 1920 or width % 2 or height % 2:
        raise ValueError("Video dimensions must be even and between 320x180 and 1920x1920.")
    if not 1 <= fps <= 60 or not 1 <= seconds_per_card <= 30:
        raise ValueError("Frame rate or card duration is outside safe limits.")
    if len(cards) * seconds_per_card > 300:
        raise ValueError("Total video duration must not exceed five minutes.")

    destination = Path(output_path)
    if destination.suffix.casefold() != ".mp4":
        raise ValueError("Video output path must use the .mp4 extension.")
    if destination.exists():
        raise FileExistsError(f"Refusing to overwrite existing video: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if audio_path is not None and not Path(audio_path).is_file():
        raise FileNotFoundError(f"Voiceover audio does not exist: {audio_path}")

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    with tempfile.TemporaryDirectory(prefix="cricket-video-") as workdir:
        frame_paths = []
        for index, card in enumerate(cards):
            frame_path = Path(workdir) / f"card-{index:02}.png"
            _render_card(card, frame_path, width, height)
            frame_paths.append(frame_path)

        transition = min(0.32, seconds_per_card * 0.22) if len(frame_paths) > 1 else 0.0
        clip_duration = seconds_per_card + (transition * (len(frame_paths) - 1) / len(frame_paths))
        filter_parts = []
        for index in range(len(frame_paths)):
            filter_parts.append(
                f"[{index}:v]zoompan=z='min(zoom+0.0009,1.12)':"
                f"x='iw/2-(iw/zoom/2)+sin(on/42)*iw*0.014':"
                f"y='ih/2-(ih/zoom/2)+cos(on/49)*ih*0.012':"
                f"d=1:s={width}x{height}:fps={fps},"
                f"trim=duration={clip_duration:.3f},setpts=PTS-STARTPTS,"
                f"setsar=1,format=yuv420p[v{index}]"
            )
        previous = "[v0]"
        for index in range(1, len(frame_paths)):
            output = f"[xfade{index}]"
            offset = index * (clip_duration - transition)
            transitions = ("smoothleft", "fade", "wipeleft", "circleopen", "fadeblack")
            transition_name = transitions[(index - 1) % len(transitions)]
            filter_parts.append(
                f"{previous}[v{index}]xfade=transition={transition_name}:"
                f"duration={transition:.3f}:offset={offset:.3f}{output}"
            )
            previous = output
        filter_parts.append(f"{previous}format=yuv420p[outv]")
        command = [ffmpeg, "-hide_banner", "-loglevel", "error"]
        for frame_path in frame_paths:
            command.extend(["-loop", "1", "-framerate", str(fps), "-t", f"{clip_duration:.3f}", "-i", str(frame_path)])
        if audio_path is not None:
            command.extend(["-i", str(audio_path)])
        command.extend([
            "-filter_complex", ";".join(filter_parts), "-map", "[outv]",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-threads", "2",
            "-movflags", "+faststart",
        ])
        if audio_path is not None:
            command.extend(["-map", f"{len(frame_paths)}:a:0", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11,apad", "-c:a", "aac", "-b:a", "192k", "-shortest"])
        else:
            command.append("-an")
        command.append(str(destination))
        result = subprocess.run(command, capture_output=True, text=True, timeout=240, check=False)
        if result.returncode:
            raise RuntimeError(f"FFmpeg failed to render video: {result.stderr.strip()}")
        verify = subprocess.run(
            [ffmpeg, "-hide_banner", "-loglevel", "error", "-i", str(destination), "-f", "null", "-"],
            capture_output=True, text=True, timeout=180, check=False,
        )
        if verify.returncode:
            raise RuntimeError(f"Rendered video failed decoding: {verify.stderr.strip()}")
        if not destination.is_file() or destination.stat().st_size < 1024:
            raise RuntimeError("FFmpeg produced an empty or incomplete MP4.")
    return destination


def render_thumbnail(card: VideoCard, output_path: str | Path) -> Path:
    destination = Path(output_path)
    if destination.suffix.casefold() not in {".jpg", ".jpeg"}:
        raise ValueError("Thumbnail output path must use .jpg or .jpeg.")
    if destination.exists():
        raise FileExistsError(f"Refusing to overwrite existing thumbnail: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="cricket-thumbnail-") as workdir:
        frame = Path(workdir) / "thumbnail.png"
        _render_card(card, frame, 1280, 720)
        with Image.open(frame) as image:
            image.convert("RGB").save(destination, format="JPEG", quality=94, optimize=True)
    return destination


def _render_card(card: VideoCard, path: Path, width: int, height: int) -> None:
    image = Image.new("RGB", (width, height), "#071522")
    if card.image_path and Path(card.image_path).is_file():
        with Image.open(card.image_path) as source:
            source = source.convert("RGB")
            source_ratio = source.width / source.height
            target_ratio = width / height
            if source_ratio > target_ratio:
                crop_width = int(source.height * target_ratio)
                left = (source.width - crop_width) // 2
                source = source.crop((left, 0, left + crop_width, source.height))
            else:
                crop_height = int(source.width / target_ratio)
                top_crop = (source.height - crop_height) // 2
                source = source.crop((0, top_crop, source.width, top_crop + crop_height))
            image = source.resize((width, height), Image.Resampling.LANCZOS)
        from PIL import ImageEnhance
        image = ImageEnhance.Brightness(image).enhance(0.78)
        shade = Image.new("RGB", (width, height), "#071522")
        image = Image.blend(image, shade, 0.14)
    draw = ImageDraw.Draw(image, "RGBA")
    portrait = height > width
    scale = width / 1080
    margin = int(64 * scale)
    panel_top = int(height * 0.055)
    panel_bottom = int(height * 0.94)
    has_photo = bool(card.image_path and Path(card.image_path).is_file())

    if has_photo:
        # Full-bleed documentary B-roll: preserve the photograph, darken only for legibility.
        gradient = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        gradient_draw = ImageDraw.Draw(gradient)
        for row in range(height):
            progress = row / max(1, height - 1)
            alpha = int(36 + 174 * (progress ** 1.8))
            gradient_draw.line((0, row, width, row), fill=(3, 10, 18, alpha))
        image = Image.alpha_composite(image.convert("RGBA"), gradient)
        draw = ImageDraw.Draw(image, "RGBA")
        # Subtle top label and a short editorial accent, not a boxed slideshow card.
        draw.rounded_rectangle((margin, panel_top, margin + int(14*scale), panel_top + int(42*scale)), radius=6, fill=(75,224,173,255))
        x = margin + int(32*scale)
        y = panel_top + int(4*scale)
        font_eyebrow = _font(19*scale, bold=True)
        font_title = _font((60 if portrait else 42)*scale, bold=True, devanagari=any("\u0900" <= ch <= "\u097f" for ch in card.title))
        font_footer = _font(15*scale)
        draw.text((x, y), card.eyebrow.upper(), font=font_eyebrow, fill=(255,255,255,245))
        title_y = int(height * (0.13 if portrait else 0.15))
        title_lines = _wrap_text(draw, card.title, font_title, width - 2*margin)
        for line in title_lines[:3]:
            draw.text((margin+3, title_y+4), line, font=font_title, fill=(0,0,0,205), stroke_width=2, stroke_fill=(0,0,0,180))
            draw.text((margin, title_y), line, font=font_title, fill=(255,255,255,255), stroke_width=1, stroke_fill=(0,0,0,160))
            title_y += int((74 if portrait else 50)*scale)
        body_font = _font(29*scale, bold=True, devanagari=any("\u0900" <= ch <= "\u097f" for ch in card.body))
        for line in _wrap_text(draw, card.body, body_font, width - 2*margin)[:2]:
            draw.text((margin+2, title_y+3), line, font=body_font, fill=(0,0,0,220))
            draw.text((margin, title_y), line, font=body_font, fill=(235,246,248,255))
            title_y += int(40*scale)
        visual_top = int(height * (0.49 if portrait else 0.52))
        visual_bottom = int(height * (0.76 if portrait else 0.78))
        _draw_visual(draw, width, height, visual_top, visual_bottom, card, scale)
        if card.footer:
            draw.text((margin, panel_bottom-int(28*scale)), card.footer[:90], font=font_footer, fill=(225,236,242,230))
        image = image.convert("RGB")
    else:
        _draw_stadium(draw, width, height)
        draw.rounded_rectangle((margin, panel_top, width - margin, panel_bottom), radius=int(30 * scale), fill=(5, 17, 29, 142), outline=(75, 224, 173, 255), width=max(2, int(3 * scale)))
        font_title = _font((56 if portrait else 34) * scale, bold=True, devanagari=any("\u0900" <= ch <= "\u097f" for ch in card.title))
        font_eyebrow = _font(20 * scale, bold=True)
        font_footer = _font(15 * scale)
        x = margin + int(42 * scale)
        y = panel_top + int(38 * scale)
        draw.text((x, y), card.eyebrow.upper(), font=font_eyebrow, fill="#4be0ad")
        y += int(70 * scale)
        title_lines = _wrap_text(draw, card.title, font_title, width - 2 * margin - int(84 * scale))
        for line in title_lines[:3]:
            draw.text((x, y), line, font=font_title, fill="#ffffff")
            y += int((68 if portrait else 42) * scale)
        body_font = _font(28*scale, bold=True, devanagari=any("\u0900" <= ch <= "\u097f" for ch in card.body))
        for line in _wrap_text(draw, card.body, body_font, width - 2*margin - int(84*scale))[:2]:
            draw.text((x+2, y+3), line, font=body_font, fill=(0,0,0,220))
            draw.text((x, y), line, font=body_font, fill="#d9f3eb")
            y += int(38*scale)
        visual_top = max(y + int(16 * scale), int(height * (0.47 if portrait else 0.49)))
        visual_bottom = int(height * (0.80 if portrait else 0.78))
        _draw_visual(draw, width, height, visual_top, visual_bottom, card, scale)
        if not portrait and card.footer:
            draw.text((x, panel_bottom - int(28 * scale)), card.footer[:70], font=font_footer, fill="#83a2b6")
    image.save(path, format="PNG", optimize=True)


def _draw_stadium(draw: ImageDraw.ImageDraw, width: int, height: int) -> None:
    # Layered floodlights, crowd tiers and a radial night-sky glow.
    for band in range(7):
        top = int(height * (0.27 + band * 0.055))
        draw.arc((-width * 0.25, top - height * 0.22, width * 1.25, top + height * 0.65), 190, 350, fill=("#173d48" if band % 2 else "#102e3d"), width=max(2, width // 220))
    for side in (int(width * 0.08), int(width * 0.92)):
        for row in range(3):
            for col in range(5):
                cx = side + (col - 2) * int(width * 0.018)
                cy = int(height * (0.13 + row * 0.035))
                draw.ellipse((cx - 5, cy - 5, cx + 5, cy + 5), fill="#d9f7e8")
    draw.ellipse((int(width * .25), int(height * .36), int(width * .75), int(height * 1.18)), fill="#164d42", outline="#3aa77c", width=max(2, width // 300))
    draw.ellipse((int(width * .39), int(height * .48), int(width * .61), int(height * .94)), fill="#c4a477", outline="#ead2a7", width=max(2, width // 360))


def _draw_visual(draw: ImageDraw.ImageDraw, width: int, height: int, top: int, bottom: int, card: VideoCard, scale: float) -> None:
    cx = width // 2
    visual_h = max(120, bottom - top)
    kind = card.visual_type
    if kind == "scoreboard":
        _draw_scoreboard(draw, width, top, bottom, card, scale)
    elif kind == "timeline":
        _draw_timeline(draw, width, top, bottom, scale)
    elif kind == "field":
        _draw_field(draw, width, top, bottom, scale)
    elif kind == "stadium":
        if not card.image_path:
            _draw_batter(draw, cx, top, bottom, scale)
    else:
        _draw_batter(draw, cx, top, bottom, scale)
    # Broadcast-style corner labels make each card feel like a segment, not a static slide.
    draw.rounded_rectangle((int(width * .73), top + 8, int(width * .91), top + int(42 * scale)), radius=10, fill="#4be0ad")
    label_font = _font(15 * scale, bold=True)
    draw.text((int(width * .755), top + int(14 * scale)), "CRICKET • DATA STORY", font=label_font, fill="#06251f")


def _draw_batter(draw: ImageDraw.ImageDraw, cx: int, top: int, bottom: int, scale: float) -> None:
    h = bottom - top
    ground = bottom - int(h * .10)
    draw.ellipse((cx - int(180*scale), ground - int(35*scale), cx + int(180*scale), ground + int(28*scale)), fill="#1d775d")
    # Batter silhouette and bat, deliberately stylised rather than a fake real player.
    head = (cx + int(45*scale), top + int(h*.30))
    r = int(27*scale)
    draw.ellipse((head[0]-r, head[1]-r, head[0]+r, head[1]+r), fill="#f2c89b")
    draw.line((cx+int(35*scale), top+int(h*.36), cx-int(20*scale), top+int(h*.62)), fill="#e8f1f6", width=int(35*scale))
    draw.line((cx-int(20*scale), top+int(h*.62), cx-int(70*scale), ground), fill="#e8f1f6", width=int(24*scale))
    draw.line((cx+int(10*scale), top+int(h*.55), cx+int(100*scale), ground), fill="#e8f1f6", width=int(24*scale))
    draw.line((cx+int(20*scale), top+int(h*.43), cx+int(150*scale), top+int(h*.17)), fill="#f2c89b", width=int(17*scale))
    draw.line((cx+int(150*scale), top+int(h*.17), cx+int(230*scale), top+int(h*.02)), fill="#d9b77c", width=int(19*scale))
    bx, by = cx + int(250*scale), top + int(h*.06)
    draw.ellipse((bx-12, by-12, bx+12, by+12), fill="#f16b5b")
    for wicket_x in (cx-int(120*scale), cx-int(100*scale), cx-int(80*scale)):
        draw.line((wicket_x, ground-int(95*scale), wicket_x, ground), fill="#f5e9d0", width=max(3,int(5*scale)))


def _draw_scoreboard(draw: ImageDraw.ImageDraw, width: int, top: int, bottom: int, card: VideoCard, scale: float) -> None:
    left, right = int(width*.12), int(width*.88)
    draw.rounded_rectangle((left, top+int(35*scale), right, bottom-int(15*scale)), radius=int(25*scale), fill="#092c35", outline="#4be0ad", width=max(2,int(3*scale)))
    value = card.stat_value or "SCORE"
    devanagari_value = any("\u0900" <= character <= "\u097F" for character in value)
    font = _font(105*scale, bold=True, devanagari=devanagari_value)
    bbox = draw.textbbox((0,0), value, font=font)
    draw.text(((width-(bbox[2]-bbox[0]))//2, top+int(70*scale)), value, font=font, fill="#f8f5e9")
    draw.text((left+int(35*scale), bottom-int(85*scale)), "MATCH DATA  •  SCORE BREAKDOWN", font=_font(19*scale,bold=True), fill="#4be0ad")


def _draw_timeline(draw: ImageDraw.ImageDraw, width: int, top: int, bottom: int, scale: float) -> None:
    labels = ("SOURCE", "SCORE", "CONTEXT", "CHECK")
    left, right = int(width * .16), int(width * .84)
    center_y = (top + bottom) // 2
    gap = (right - left) // (len(labels) - 1)
    node_radius = int(24 * scale)
    draw.line((left, center_y, right, center_y), fill="#4be0ad", width=max(3, int(5 * scale)))
    for index, label in enumerate(labels):
        x = left + index * gap
        draw.ellipse((x-node_radius, center_y-node_radius, x+node_radius, center_y+node_radius), fill="#4be0ad", outline="#e8fff5", width=max(2, int(3*scale)))
        font = _font(16 * scale, bold=True)
        bounds = draw.textbbox((0, 0), label, font=font)
        draw.text((x-(bounds[2]-bounds[0])//2, center_y+node_radius+int(22*scale)), label, font=font, fill="#eaf5f5")


def _draw_field(draw: ImageDraw.ImageDraw, width: int, top: int, bottom: int, scale: float) -> None:
    cx = width//2
    cy = (top+bottom)//2
    rx, ry = int(width*.29), int((bottom-top)*.48)
    draw.ellipse((cx-rx,cy-ry,cx+rx,cy+ry),outline="#72d5a5",width=max(3,int(5*scale)),fill="#14533f")
    draw.rounded_rectangle((cx-int(35*scale),cy-int(ry*.55),cx+int(35*scale),cy+int(ry*.55)),radius=8,fill="#c6a77a")
    for angle_x, angle_y in [(-.7,-.5),(.0,-.78),(.7,-.5),(-.85,.05),(.85,.05),(-.55,.65),(.55,.65)]:
        px,py=cx+int(rx*angle_x),cy+int(ry*angle_y)
        draw.ellipse((px-10,py-10,px+10,py+10),fill="#f4d18e",outline="#062b22",width=3)
    draw.ellipse((cx-12,cy-12,cx+12,cy+12),fill="#f16b5b")


def _font(
    size: float,
    *,
    bold: bool = False,
    devanagari: bool = False,
) -> ImageFont.FreeTypeFont:
    family = "devanagari" if devanagari else "latin"
    candidates = FONT_PATH_CANDIDATES[family][bold]
    for font_path in candidates:
        if font_path.is_file():
            return ImageFont.truetype(str(font_path), max(12, round(size)))
    checked_paths = ", ".join(str(path) for path in candidates)
    raise FileNotFoundError(f"No compatible {family} {'bold' if bold else 'regular'} font found; checked: {checked_paths}")


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont | ImageFont.ImageFont, max_width: int) -> list[str]:
    words = text.split()
    if not words:
        return []
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        if draw.textbbox((0, 0), candidate, font=font)[2] <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines



def burn_in_subtitles(
    video_path: str | Path,
    subtitle_path: str | Path,
    *,
    duration_seconds: float,
) -> Path:
    """Burn large, readable Roman Hinglish captions into the vertical video."""
    video = Path(video_path)
    subtitle_file = Path(subtitle_path)
    if not video.is_file() or not subtitle_file.is_file():
        raise FileNotFoundError("Video and subtitle files must exist before caption rendering.")
    if duration_seconds <= 0 or duration_seconds > 300:
        raise ValueError("Caption duration must be between zero and five minutes.")

    cues = _read_srt_cues(subtitle_file.read_text(encoding="utf-8"))
    if not cues:
        return video
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    temporary = video.with_name(video.stem + ".captioned.mp4")
    temporary.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory(prefix="cricket-captions-") as workdir:
        overlay_paths = []
        for index, (start, end, text) in enumerate(cues):
            overlay_path = Path(workdir) / f"caption-{index:03}.png"
            overlay = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
            draw = ImageDraw.Draw(overlay)
            font = _font(54, bold=True, devanagari=False)
            max_width = 930
            lines = _wrap_text(draw, text.upper(), font, max_width)
            if len(lines) > 2:
                lines = lines[:2]
            line_heights = [draw.textbbox((0, 0), line, font=font)[3] for line in lines]
            text_height = sum(line_heights) + max(0, len(lines)-1) * 10
            box_top = 1920 - text_height - 285
            box_bottom = box_top + text_height + 70
            draw.rounded_rectangle((42, box_top, 1038, box_bottom), radius=30, fill=(3, 12, 22, 242), outline=(75, 224, 173, 255), width=5)
            draw.rounded_rectangle((42, box_top, 57, box_bottom), radius=7, fill=(255, 190, 61, 255))
            y = box_top + 32
            for line, line_height in zip(lines, line_heights):
                bounds = draw.textbbox((0, 0), line, font=font)
                x = (1080 - (bounds[2] - bounds[0])) // 2
                draw.text((x+3, y+4), line, font=font, fill=(0, 0, 0, 230), stroke_width=2, stroke_fill=(0, 0, 0, 220))
                draw.text((x, y), line, font=font, fill=(255, 226, 112, 255), stroke_width=1, stroke_fill=(0, 0, 0, 220))
                y += line_height + 10
            overlay.save(overlay_path, format="PNG")
            overlay_paths.append((overlay_path, start, end))

        command = [ffmpeg, "-hide_banner", "-loglevel", "error", "-i", str(video)]
        for overlay_path, _, _ in overlay_paths:
            command.extend(["-loop", "1", "-framerate", "24", "-i", str(overlay_path)])
        filter_parts = []
        previous = "[0:v]"
        for index, (_, start, end) in enumerate(overlay_paths, start=1):
            output = f"[caption{index}]"
            enable = f"between(t\\,{start:.3f}\\,{end:.3f})"
            filter_parts.append(f"{previous}[{index}:v]overlay=0:0:enable='{enable}'{output}")
            previous = output
        command.extend([
            "-filter_complex", ";".join(filter_parts),
            "-map", previous, "-map", "0:a?",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "24",
            "-threads", "1", "-c:a", "copy", "-t", f"{duration_seconds:.3f}",
            "-movflags", "+faststart", str(temporary),
        ])
        result = subprocess.run(command, capture_output=True, text=True, timeout=300, check=False)
        if result.returncode or not temporary.is_file() or temporary.stat().st_size < 1024:
            temporary.unlink(missing_ok=True)
            raise RuntimeError(f"Caption burn-in failed: {result.stderr.strip()}")
    temporary.replace(video)
    return video


def _read_srt_cues(source: str) -> list[tuple[float, float, str]]:
    import re
    pattern = re.compile(
        r"\d+\s*\n(\d{2}:\d{2}:\d{2},\d{3})\s+-->\s+"
        r"(\d{2}:\d{2}:\d{2},\d{3})\s*\n(.+?)(?=\n\s*\n|\Z)",
        re.DOTALL,
    )
    def seconds(timestamp: str) -> float:
        hours, minutes, remainder = timestamp.split(":")
        whole, millis = remainder.split(",")
        return int(hours)*3600 + int(minutes)*60 + int(whole) + int(millis)/1000
    cues = []
    for match in pattern.finditer(source.strip()):
        start, end = seconds(match.group(1)), seconds(match.group(2))
        text = " ".join(match.group(3).split())
        if end > start and text:
            cues.append((start, end, text))
    return cues
