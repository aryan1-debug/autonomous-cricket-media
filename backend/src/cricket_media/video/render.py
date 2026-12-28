import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont


FONT_PATH_CANDIDATES = {
    False: (
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
    ),
    True: (
        Path("C:/Windows/Fonts/arialbd.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
    ),
}


@dataclass(frozen=True)
class VideoCard:
    eyebrow: str
    title: str
    body: str
    footer: str = ""


def render_video(
    cards: tuple[VideoCard, ...],
    output_path: str | Path,
    *,
    width: int = 1280,
    height: int = 720,
    fps: int = 24,
    seconds_per_card: int = 3,
    audio_path: str | Path | None = None,
) -> Path:
    if not cards:
        raise ValueError("At least one video card is required.")
    if len(cards) > 20:
        raise ValueError("A video may contain at most 20 cards.")
    if (
        width < 320
        or height < 180
        or width > 1920
        or height > 1920
        or width % 2
        or height % 2
    ):
        raise ValueError(
            "Video dimensions must be even and between 320x180 and 1920x1920."
        )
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

        filter_parts = []
        for index in range(len(frame_paths)):
            filter_parts.append(
                f"[{index}:v]trim=duration={seconds_per_card},"
                f"setpts=PTS-STARTPTS,fps={fps},"
                f"scale={width}:{height},setsar=1,format=yuv420p[v{index}]"
            )
        inputs = "".join(f"[v{index}]" for index in range(len(frame_paths)))
        filter_parts.append(
            f"{inputs}concat=n={len(frame_paths)}:v=1:a=0[outv]"
        )

        command = [ffmpeg, "-hide_banner", "-loglevel", "error"]
        for frame_path in frame_paths:
            command.extend([
                "-loop",
                "1",
                "-framerate",
                str(fps),
                "-t",
                str(seconds_per_card),
                "-i",
                str(frame_path),
            ])
        if audio_path is not None:
            command.extend(["-i", str(audio_path)])
        command.extend(
            [
                "-filter_complex",
                ";".join(filter_parts),
                "-map",
                "[outv]",
                "-c:v",
                "libx264",
                "-preset",
                "ultrafast",
                "-crf",
                "26",
                "-threads",
                "1",
                "-movflags",
                "+faststart",
            ]
        )
        if audio_path is not None:
            command.extend(["-map", f"{len(frame_paths)}:a:0", "-af", "apad", "-c:a", "aac", "-b:a", "128k", "-shortest"])
        else:
            command.append("-an")
        command.append(str(destination))
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
        if result.returncode:
            raise RuntimeError(
                f"FFmpeg failed to render video: {result.stderr.strip()}"
            )

        verify = subprocess.run(
            [
                ffmpeg,
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                str(destination),
                "-f",
                "null",
                "-",
            ],
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
        if verify.returncode:
            raise RuntimeError(
                f"Rendered video failed decoding: {verify.stderr.strip()}"
            )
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
            image.convert("RGB").save(destination, format="JPEG", quality=90, optimize=True)
    return destination


def _render_card(card: VideoCard, path: Path, width: int, height: int) -> None:
    image = Image.new("RGB", (width, height), "#101c28")
    draw = ImageDraw.Draw(image)
    _draw_pitch(draw, width, height)

    scale = width / 1280
    font_title = _font(72 * scale, bold=True)
    font_body = _font(38 * scale)
    font_eyebrow = _font(24 * scale, bold=True)
    font_footer = _font(19 * scale)

    left = int(96 * scale)
    top = int(92 * scale)
    draw.rounded_rectangle(
        (left, top, width - left, height - top),
        radius=int(28 * scale),
        fill="#101c28",
        outline="#54d6a0",
        width=max(2, int(3 * scale)),
    )
    draw.text(
        (left + int(46 * scale), top + int(42 * scale)),
        card.eyebrow.upper(),
        font=font_eyebrow,
        fill="#54d6a0",
    )

    title_lines = _wrap_text(draw, card.title, font_title, width - int(320 * scale))
    y = top + int(106 * scale)
    for line in title_lines[:2]:
        draw.text(
            (left + int(46 * scale), y),
            line,
            font=font_title,
            fill="#f3f7fa",
        )
        y += int(88 * scale)

    body_lines = _wrap_text(draw, card.body, font_body, width - int(320 * scale))
    y += int(20 * scale)
    for line in body_lines[:3]:
        draw.text(
            (left + int(46 * scale), y),
            line,
            font=font_body,
            fill="#c4d2dc",
        )
        y += int(52 * scale)

    if card.footer:
        draw.text(
            (left + int(46 * scale), height - top - int(48 * scale)),
            card.footer,
            font=font_footer,
            fill="#95a9b8",
        )
    image.save(path, format="PNG", optimize=True)


def _draw_pitch(draw: ImageDraw.ImageDraw, width: int, height: int) -> None:
    center_x = int(width * 0.80)
    center_y = int(height * 0.52)
    radius = int(min(width, height) * 0.22)
    draw.ellipse(
        (
            center_x - radius,
            center_y - radius,
            center_x + radius,
            center_y + radius,
        ),
        outline="#274a4d",
        width=max(2, width // 320),
    )
    draw.ellipse(
        (
            center_x - int(radius * 0.66),
            center_y - int(radius * 0.66),
            center_x + int(radius * 0.66),
            center_y + int(radius * 0.66),
        ),
        outline="#274a4d",
        width=max(2, width // 420),
    )
    pitch_width = int(width * 0.09)
    pitch_height = int(height * 0.34)
    draw.rounded_rectangle(
        (
            center_x - pitch_width // 2,
            center_y - pitch_height // 2,
            center_x + pitch_width // 2,
            center_y + pitch_height // 2,
        ),
        radius=max(4, width // 160),
        fill="#243b3d",
        outline="#4a7468",
        width=max(2, width // 640),
    )
    ball_radius = max(8, width // 80)
    draw.ellipse(
        (
            center_x + int(radius * 0.48) - ball_radius,
            center_y - int(radius * 0.50) - ball_radius,
            center_x + int(radius * 0.48) + ball_radius,
            center_y - int(radius * 0.50) + ball_radius,
        ),
        fill="#d8795b",
    )


def _font(
    size: float, *, bold: bool = False
) -> ImageFont.FreeTypeFont:
    candidates = FONT_PATH_CANDIDATES[bold]
    for font_path in candidates:
        if font_path.is_file():
            return ImageFont.truetype(str(font_path), max(12, round(size)))
    checked_paths = ", ".join(str(path) for path in candidates)
    raise FileNotFoundError(
        f"No compatible {'bold' if bold else 'regular'} display font found; "
        f"checked: {checked_paths}"
    )


def _wrap_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    max_width: int,
) -> list[str]:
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
