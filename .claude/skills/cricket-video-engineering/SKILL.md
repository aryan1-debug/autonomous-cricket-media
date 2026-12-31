---
name: cricket-video-engineering
description: Build and maintain the automated cricket video pipeline using FFmpeg, Remotion, HyperFrames, Auto-Editor and Whisper.cpp with reproducible media QA.
license: MIT
---

# Cricket Video Engineering

Adapted from ECC video-editing and backend-patterns practices.

## Pipeline responsibilities
- Python: research, evidence, script/scene data, asset manifests, metadata and orchestration.
- FFmpeg: deterministic muxing, normalization, format conversion, subtitle burn-in and final encode.
- Remotion: scene composition, typography, score graphics, transitions and data animation.
- HyperFrames: reusable motion-graphic sequences and linted compositions.
- Auto-Editor: pacing only when its output can be validated and does not damage speech.
- Whisper.cpp: transcription/caption verification; generated captions must be checked against narration.

## Non-negotiables
1. Every story beat must have a corresponding visual change. Do not reuse one static visual for the whole video.
2. Use scene-specific visuals and camera/motion variation; avoid repetitive stock loops.
3. Keep all facts and names consistent between script, voice, on-screen text and metadata.
4. Keep source/asset credits with the rendered artifact.
5. Preserve aspect ratio, frame rate, audio sync and readable safe margins.
6. Never silently swallow a required Short render or QA failure. Optional long-form enhancements may be non-blocking only if the core long video remains valid and that limitation is reported.
7. Never overwrite source assets; write generated outputs to the configured output directory.

## Required checks
- Render a small fixture composition before large production changes.
- Probe final media with ffprobe; validate dimensions, frame rate, duration, audio stream and non-zero file size.
- Check SRT timing/order and Roman Hinglish requirement.
- Compare scene manifest against rendered scene count and reject missing assets.
- Validate package attribution and source manifest.
- Keep commands pinned/reproducible and avoid unreviewed remote shell execution.

## Failure handling
Capture command, exit code, relevant stderr and artifact path. Retry only after identifying a distinct likely cause. A missing optional tool must not be reported as a successful enhancement.
