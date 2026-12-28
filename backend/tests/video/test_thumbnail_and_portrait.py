from pathlib import Path

from PIL import Image

from cricket_media.video.render import VideoCard, render_thumbnail, render_video


def test_render_supports_portrait_video(tmp_path: Path) -> None:
    output = tmp_path / "portrait.mp4"
    render_video(
        (VideoCard("Demo", "Portrait cricket short", "Vertical video preview."),),
        output,
        width=320,
        height=568,
        fps=2,
        seconds_per_card=1,
    )
    assert output.is_file()
    assert output.stat().st_size > 1024


def test_render_thumbnail_is_1280_by_720(tmp_path: Path) -> None:
    output = render_thumbnail(
        VideoCard("Cricket", "Short video", "Original graphics."),
        tmp_path / "thumbnail.jpg",
    )
    with Image.open(output) as image:
        assert image.size == (1280, 720)
