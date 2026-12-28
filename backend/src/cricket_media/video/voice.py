import os
import shutil
import subprocess
from pathlib import Path


def synthesize_voiceover(
    text: str,
    output_path: str | Path,
    *,
    voice: str = "en-in",
    speed: int = 148,
) -> Path:
    """Create speech offline: Piper when configured, otherwise eSpeak NG/eSpeak."""
    cleaned = " ".join(text.split())
    if not cleaned:
        raise ValueError("Voiceover text cannot be empty.")
    if not 100 <= speed <= 220:
        raise ValueError("Speech speed must be between 100 and 220 words per minute.")

    destination = Path(output_path)
    if destination.suffix.casefold() != ".wav":
        raise ValueError("Voiceover output path must use the .wav extension.")
    if destination.exists():
        raise FileExistsError(f"Refusing to overwrite existing audio: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)

    piper_model = os.environ.get("PIPER_MODEL", "").strip()
    piper_executable = shutil.which("piper")
    if piper_executable and piper_model and Path(piper_model).is_file():
        result = subprocess.run(
            [piper_executable, "--model", piper_model, "--output_file", str(destination)],
            input=cleaned,
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
        if result.returncode and destination.exists():
            destination.unlink()
        if result.returncode == 0 and destination.is_file() and destination.stat().st_size >= 1024:
            return destination
        detail = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(f"Piper voice generation failed: {detail or 'no audio output'}")

    executable = shutil.which("espeak-ng") or shutil.which("espeak")
    if executable is None:
        raise RuntimeError(
            "No offline speech engine found. Install eSpeak NG, or configure Piper "
            "with PIPER_MODEL pointing to a downloaded local voice model. "
            "No paid online TTS service is called."
        )
    result = subprocess.run(
        [executable, "-v", voice, "-s", str(speed), "-w", str(destination), cleaned],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    if result.returncode or not destination.is_file() or destination.stat().st_size < 1024:
        detail = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(f"Offline voice generation failed: {detail or 'no audio output'}")
    return destination
