import os
import shutil
import subprocess
import sys
import wave
from pathlib import Path


def synthesize_voiceover(
    text: str,
    output_path: str | Path,
    *,
    voice: str = "hi",
    speed: int = 148,
) -> Path:
    """Create Hindi narration using neural providers, with an explicit quality gate."""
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

    # First choice: compact, Apache-2.0 Mithi Hindi model, running locally on CPU.
    mithi_dir = os.environ.get("MITHI_MODEL_DIR", "").strip()
    if mithi_dir and (Path(mithi_dir) / "run.py").is_file():
        temporary_wav = destination.with_name(destination.stem + ".mithi.wav")
        temporary_wav.unlink(missing_ok=True)
        command = [
            sys.executable,
            str(Path(mithi_dir) / "run.py"),
            "--device", "cpu",
            "--threads", os.environ.get("MITHI_THREADS", "4"),
            "--lang", "hi",
            "--voice", os.environ.get("MITHI_VOICE", "satvik"),
            "--text", cleaned,
            "--out", str(temporary_wav),
        ]
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=300, check=False)
            if result.returncode == 0 and temporary_wav.is_file() and temporary_wav.stat().st_size >= 1024:
                with wave.open(str(temporary_wav), "rb") as audio:
                    duration = audio.getnframes() / audio.getframerate()
                if duration >= 1.0:
                    temporary_wav.replace(destination)
                    _record_engine(
                        destination,
                        "Mithi v2 Flash Satvik Hindi voice | Apache-2.0 | https://huggingface.co/Oomni/mithi-v2-flash",
                    )
                    return destination
            detail = result.stderr.strip() or result.stdout.strip() or "Mithi produced invalid audio."
        except Exception as exc:
            detail = str(exc)
        temporary_wav.unlink(missing_ok=True)
        if os.environ.get("MITHI_REQUIRED", "").lower() in {"1", "true", "yes"}:
            raise RuntimeError(f"Required Mithi Hindi neural voice failed: {detail}")
    elif os.environ.get("MITHI_REQUIRED", "").lower() in {"1", "true", "yes"}:
        raise RuntimeError("Mithi is required but MITHI_MODEL_DIR does not contain run.py.")

    # Second choice: Microsoft's neural Hindi voice. This requires internet.
    edge_voice = os.environ.get("EDGE_TTS_VOICE", "").strip()
    edge_required = os.environ.get("EDGE_TTS_REQUIRED", "").lower() in {"1", "true", "yes"}
    edge_executable = shutil.which("edge-tts")
    if edge_voice and edge_executable:
        temporary_mp3 = destination.with_name(destination.stem + ".edge.mp3")
        temporary_mp3.unlink(missing_ok=True)
        try:
            command = [
                edge_executable,
                f"--voice={edge_voice}",
                "--rate=-8%",
                "--pitch=-2Hz",
                "--text", cleaned,
                "--write-media", str(temporary_mp3),
            ]
            result = subprocess.run(command, capture_output=True, text=True, timeout=180, check=False)
            if result.returncode != 0 or not temporary_mp3.is_file() or temporary_mp3.stat().st_size < 1024:
                raise RuntimeError(result.stderr.strip() or result.stdout.strip() or "Edge TTS returned no audio.")
            _convert_mp3_to_wav(temporary_mp3, destination)
            temporary_mp3.unlink(missing_ok=True)
            _record_engine(destination, f"Microsoft Edge neural TTS {edge_voice} via edge-tts; online service")
            return destination
        except Exception as exc:
            temporary_mp3.unlink(missing_ok=True)
            destination.unlink(missing_ok=True)
            if edge_required:
                raise RuntimeError(f"Required Edge neural Hindi voice failed: {exc}") from exc
    elif edge_required:
        raise RuntimeError("Edge neural Hindi voice is required but EDGE_TTS_VOICE or edge-tts is unavailable.")

    # Third choice: Google Hindi TTS. This is also an online fallback.
    gtts_required = os.environ.get("GTTS_REQUIRED", "").lower() in {"1", "true", "yes"}
    gtts_enabled = os.environ.get("GTTS_ENABLED", "").lower() in {"1", "true", "yes"} or gtts_required
    if gtts_enabled:
        temporary_mp3 = destination.with_name(destination.stem + ".gtts.mp3")
        temporary_mp3.unlink(missing_ok=True)
        try:
            from gtts import gTTS
            gTTS(text=cleaned, lang="hi", tld="co.in", slow=False).save(str(temporary_mp3))
            if not temporary_mp3.is_file() or temporary_mp3.stat().st_size < 1024:
                raise RuntimeError("Google Hindi TTS returned an empty MP3.")
            _convert_mp3_to_wav(temporary_mp3, destination)
            temporary_mp3.unlink(missing_ok=True)
            _record_engine(destination, "Google Hindi TTS via gTTS; online service")
            return destination
        except Exception as exc:
            temporary_mp3.unlink(missing_ok=True)
            destination.unlink(missing_ok=True)
            if gtts_required:
                raise RuntimeError(f"Required Hindi online TTS fallback failed: {exc}") from exc

    # Optional offline Piper model for local runs; check its own MODEL_CARD license.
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
                _record_engine(destination, "Piper voice model; check configured MODEL_CARD for dataset license")
                return destination
            destination.unlink(missing_ok=True)
            raise RuntimeError("Piper produced an empty WAV file.")
        except Exception as exc:
            destination.unlink(missing_ok=True)
            if os.environ.get("PIPER_REQUIRED", "").lower() in {"1", "true", "yes"}:
                raise RuntimeError(f"Required Piper neural voice failed: {exc}") from exc

    if os.environ.get("PIPER_REQUIRED", "").lower() in {"1", "true", "yes"}:
        raise RuntimeError("Piper is required for this render but no valid PIPER_MODEL is configured.")
    if os.environ.get("NO_ESPEAK_FALLBACK", "").lower() in {"1", "true", "yes"}:
        raise RuntimeError("No approved neural Hindi voice provider succeeded; eSpeak fallback is disabled.")

    executable = shutil.which("espeak-ng") or shutil.which("espeak")
    if executable is None:
        raise RuntimeError("No speech engine found. Configure a neural voice or install eSpeak NG.")
    result = subprocess.run(
        [executable, "-v", voice, "-s", str(speed), "-w", str(destination), cleaned],
        capture_output=True, text=True, timeout=120, check=False,
    )
    if result.returncode or not destination.is_file() or destination.stat().st_size < 1024:
        detail = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(f"Offline voice generation failed: {detail or 'no audio output'}")
    _record_engine(destination, f"eSpeak voice {voice}; offline synthetic speech")
    return destination


def _convert_mp3_to_wav(source: Path, destination: Path) -> None:
    import imageio_ffmpeg
    result = subprocess.run(
        [
            imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error",
            "-y", "-i", str(source), "-ac", "1", "-ar", "24000",
            "-c:a", "pcm_s16le", str(destination),
        ],
        capture_output=True, text=True, timeout=120, check=False,
    )
    if result.returncode or not destination.is_file() or destination.stat().st_size < 1024:
        raise RuntimeError(result.stderr.strip() or "MP3 to WAV conversion failed.")
    with wave.open(str(destination), "rb") as audio:
        if audio.getnframes() / audio.getframerate() < 1.0:
            raise RuntimeError("Generated speech is too short to be valid narration.")


def _record_engine(audio_path: Path, description: str) -> None:
    sidecar = audio_path.with_name("voiceover.engine.txt")
    sidecar.write_text(description.strip() + "\n", encoding="utf-8")
