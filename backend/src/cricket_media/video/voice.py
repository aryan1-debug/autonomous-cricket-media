import os
import shutil
import subprocess
from pathlib import Path


def synthesize_voiceover(
    text: str,
    output_path: str | Path,
    *,
    voice: str = "hi",
    speed: int = 148,
) -> Path:
    """Create speech with a configured neural Piper voice; eSpeak is emergency fallback only."""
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
        command = [piper_executable, "--model", piper_model, "--output_file", str(destination)]
        length_scale = os.environ.get("PIPER_LENGTH_SCALE", "1.08").strip()
        try:
            scale = float(length_scale)
        except ValueError as exc:
            raise ValueError("PIPER_LENGTH_SCALE must be a number.") from exc
        if not 0.75 <= scale <= 1.35:
            raise ValueError("PIPER_LENGTH_SCALE must be between 0.75 and 1.35.")
        command.extend(["--length_scale", str(scale)])
        result = subprocess.run(
            command, input=cleaned, capture_output=True, text=True,
            timeout=240, check=False,
        )
        if result.returncode == 0 and destination.is_file() and destination.stat().st_size >= 1024:
            return destination
        destination.unlink(missing_ok=True)
        detail = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(f"Piper neural voice generation failed: {detail or 'no audio output'}")

    if os.environ.get("PIPER_REQUIRED", "").lower() in {"1", "true", "yes"}:
        raise RuntimeError("Piper is required for this render but no valid PIPER_MODEL/piper executable is configured.")

    executable = shutil.which("espeak-ng") or shutil.which("espeak")
    if executable is None:
        raise RuntimeError("No speech engine found. Configure Piper or install eSpeak NG.")
    result = subprocess.run(
        [executable, "-v", voice, "-s", str(speed), "-w", str(destination), cleaned],
        capture_output=True, text=True, timeout=120, check=False,
    )
    if result.returncode or not destination.is_file() or destination.stat().st_size < 1024:
        detail = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(f"Offline voice generation failed: {detail or 'no audio output'}")
    return destination
