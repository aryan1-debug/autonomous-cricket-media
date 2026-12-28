from pathlib import Path

import pytest

from cricket_media.video.cinematic import finish_video


def test_cinematic_finish_requires_existing_video(tmp_path) -> None:
    with pytest.raises(FileNotFoundError):
        finish_video(tmp_path / "missing.mp4", duration_seconds=12)


def test_cinematic_finish_rejects_invalid_music_volume(tmp_path) -> None:
    video = tmp_path / "draft.mp4"
    video.write_bytes(b"placeholder")
    with pytest.raises(ValueError, match="volume"):
        finish_video(video, duration_seconds=12, music_volume=0.5)


def test_cinematic_finish_requires_existing_music(tmp_path) -> None:
    video = tmp_path / "draft.mp4"
    video.write_bytes(b"placeholder")
    with pytest.raises(FileNotFoundError, match="music"):
        finish_video(video, duration_seconds=12, music_path=tmp_path / "missing.wav")
