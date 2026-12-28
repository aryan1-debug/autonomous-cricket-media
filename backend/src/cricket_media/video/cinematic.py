import subprocess
from pathlib import Path

import imageio_ffmpeg


def finish_video(
    video_path: str | Path,
    *,
    duration_seconds: float,
    music_path: str | Path | None = None,
    music_volume: float = 0.12,
    fps: int = 60,
) -> Path:
    """Add restrained camera motion, gentle fades and optional ducked music."""
    video = Path(video_path)
    if not video.is_file():
        raise FileNotFoundError(video)
    if not 24 <= fps <= 60:
        raise ValueError("Final video frame rate must be between 24 and 60 FPS.")
    if duration_seconds <= 0:
        raise ValueError("Video duration must be positive.")
    if not 0.0 <= music_volume <= 0.35:
        raise ValueError("Background music volume must be between 0 and 0.35.")
    if music_path is not None and not Path(music_path).is_file():
        raise FileNotFoundError(f"Background music file not found: {music_path}")

    temporary = video.with_name(video.stem + ".cinematic.mp4")
    if temporary.exists():
        temporary.unlink()
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    fade_out_start = max(0.0, duration_seconds - 0.4)
    visual_filter = (
        "zoompan=z='min(zoom+0.00028,1.065)':"
        "x='iw/2-(iw/zoom/2)+sin(on/52)*iw*0.006':"
        "y='ih/2-(ih/zoom/2)+cos(on/61)*ih*0.005':d=1:"
        f"s=1080x1920:fps={fps},"
        "fade=t=in:st=0:d=0.35,"
        f"fade=t=out:st={fade_out_start:.3f}:d=0.4,"
        "format=yuv420p"
    )
    command = [ffmpeg, "-hide_banner", "-loglevel", "error", "-i", str(video)]
    if music_path is not None:
        command.extend(["-stream_loop", "-1", "-i", str(music_path)])
        audio_filter = (
            f"[1:a]volume={music_volume:.3f}[music];"
            "[music][0:a]sidechaincompress=threshold=0.025:"
            "ratio=8:attack=20:release=280[ducked];"
            "[0:a][ducked]amix=inputs=2:duration=first:"
            "dropout_transition=2[aout]"
        )
        command.extend([
            "-filter_complex", f"[0:v]{visual_filter}[vout];{audio_filter}",
            "-map", "[vout]", "-map", "[aout]",
        ])
    else:
        command.extend(["-vf", visual_filter, "-map", "0:v:0", "-map", "0:a?"])
    command.extend([
        "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-r", str(fps),
        "-threads", "1", "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart", "-t", f"{duration_seconds:.3f}",
        str(temporary),
    ])
    result = subprocess.run(command, capture_output=True, text=True, timeout=300, check=False)
    if result.returncode or not temporary.is_file() or temporary.stat().st_size < 1024:
        temporary.unlink(missing_ok=True)
        raise RuntimeError(f"Cinematic finishing failed: {result.stderr.strip()}")
    temporary.replace(video)
    return video
