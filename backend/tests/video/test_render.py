import subprocess
from pathlib import Path

import imageio_ffmpeg
import pytest

from cricket_media.video.render import VideoCard, render_video


def test_render_creates_decodable_mp4(tmp_path: Path) -> None:
    output = tmp_path / "demo.mp4"
    result = render_video(
        (
            VideoCard("Demo", "Cricket stories", "Original graphics only."),
            VideoCard("Context", "No live claims", "Historical is not live."),
        ),
        output,
        width=320,
        height=180,
        fps=2,
        seconds_per_card=1,
    )

    assert result == output
    assert output.stat().st_size > 1024
    decode = subprocess.run(
        [
            imageio_ffmpeg.get_ffmpeg_exe(),
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(output),
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert decode.returncode == 0, decode.stderr


@pytest.mark.parametrize(
    "cards, path, width, height",
    [
        ((), "demo.mp4", 320, 180),
        ((VideoCard("Demo", "Title", "Body"),), "demo.mov", 320, 180),
        ((VideoCard("Demo", "Title", "Body"),), "demo.mp4", 319, 180),
    ],
)
def test_render_rejects_invalid_input(
    tmp_path: Path,
    cards: tuple[VideoCard, ...],
    path: str,
    width: int,
    height: int,
) -> None:
    with pytest.raises(ValueError):
        render_video(cards, tmp_path / path, width=width, height=height)


def test_render_does_not_overwrite_existing_output(tmp_path: Path) -> None:
    output = tmp_path / "existing.mp4"
    output.write_bytes(b"keep this file")

    with pytest.raises(FileExistsError):
        render_video(
            (VideoCard("Demo", "Title", "Body"),),
            output,
            width=320,
            height=180,
        )

    assert output.read_bytes() == b"keep this file"
