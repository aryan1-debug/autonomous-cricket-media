import os
import shutil
import subprocess
import wave
from pathlib import Path


def synthesize_voiceover(
    text: str,
    output_path: str | Path,
    *,
    voice: str = "hi",
    speed: int = 148,
) -> Path:
    """Prefer Piper neural Hindi speech with deliberate pacing; retain an explicit fallback."""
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
    if piper_model and Path(piper_model).is_file():
        try:
            try:
                from piper_tts import PiperVoice, SynthesisConfig
            except ImportError:
                from piper import PiperVoice, SynthesisConfig
            synthesis = SynthesisConfig(
                length_scale=1.12,
                noise_scale=0.667,
                noise_w_scale=0.8,
                volume=1.0,
                normalize_audio=True,
                sentence_silence=0.28,
            )
            neural_voice = PiperVoice.load(piper_model)
            with wave.open(str(destination), "wb") as wav_file:
                neural_voice.synthesize_wav(cleaned, wav_file, syn_config=synthesis)
            if destination.is_file() and destination.stat().st_size >= 1024:
                return destination
            destination.unlink(missing_ok=True)
            raise RuntimeError("Piper produced an empty WAV file.")
        except Exception as exc:
            destination.unlink(missing_ok=True)
            if os.environ.get("PIPER_REQUIRED", "").lower() in {"1", "true", "yes"}:
                raise RuntimeError(f"Required Piper neural voice failed: {exc}") from exc

    if os.environ.get("PIPER_REQUIRED", "").lower() in {"1", "true", "yes"}:
        raise RuntimeError("Piper is required for this render but no valid PIPER_MODEL is configured.")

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
