---
name: cricket-eval-regression
description: Define repeatable quality evaluations for cricket story selection, scripts, visual diversity, rendering and publication.
license: MIT
---

# Cricket Eval and Regression

Adapted from ECC eval-harness and module-regression.

## Evaluation fixtures
Maintain small synthetic fixtures for:
- source-backed historical score facts;
- hook variation and title accuracy;
- script-to-scene coverage;
- visual diversity across adjacent scenes and separate videos;
- Roman Hinglish subtitle formatting;
- output dimensions, FPS, duration, audio and sync;
- publish metadata and attribution.

## Grading
- Prefer deterministic assertions for facts, file presence, scene count, metadata and media properties.
- Use human review for story quality, visual appeal, voice naturalness and misleading framing.
- Never use a model score to override a failed deterministic check.
- Compare the same fixture and thresholds before and after a change.

## Regression policy
A change to research must run research tests; a change to scripts must run script and metadata tests; a change to rendering must run render/ffprobe checks; a change to publishing must run auth and upload-client tests without exposing credentials.

Record baseline, candidate commit, test command, result, skipped cases and known limitations. Never call a queued or partially completed workflow green.
