# Automation research and design decisions

Reviewed public projects on 2026-12-28:

- [darkzOGx/youtube-automation-agent](https://github.com/darkzOGx/youtube-automation-agent) — local storyboard rendering, script review before media generation, scene repair, resumable checkpoints, review ZIPs, evidence tracking, captions, motion, ducked music, and post-publication learning.
- [Zulgo/video-generation-automation](https://github.com/Zulgo/video-generation-automation) — staged research-to-publish pipeline with separate QA and rendering stages.
- [AnushkaDevruwan/Youtube-ai-story-agent](https://github.com/AnushkaDevruwan/Youtube-ai-story-agent) — local TTS, animated captions, Ken Burns motion, batch production, and per-video archives.
- [khan-masud/YT-Automator](https://github.com/khan-masud/YT-Automator) — topic deduplication, researched scripts, voice-timed scene changes, factual QA, private-first publishing, and history-aware topic selection.
- [Deady456/faceless-video-pipeline](https://github.com/Deady456/faceless-video-pipeline) — independently runnable production phases, patch-level review, SRT, metadata, chapters, and thumbnail variants.
- [crl33/ai-youtube-shorts-generator](https://github.com/crl33/ai-youtube-shorts-generator) — paired visual assets, scene-aware narration timing, FFmpeg transitions, and vertical footage handling.

## What this project adopts now

- CPU/local FFmpeg rendering remains the default; no cloud render provider is required.
- Slow Ken Burns motion and fades are applied to generated Shorts.
- Piper can be selected as a local TTS engine through `PIPER_MODEL`; eSpeak remains the fallback.
- Optional user-supplied, rights-cleared music is mixed quietly and ducked under narration.
- SRT cues are aligned across the measured voiceover duration rather than assigned a fixed three seconds per cue.
- A metadata JSON includes title, description, tags, hashtags, Sports category, source links, historical-data disclosure, and a private-draft default.
- A review ZIP packages the MP4, thumbnail, narration, script, captions, source notes, and metadata.
- GitHub Actions validates and stores a review artifact; it does not publish automatically.

## Cricket-specific safeguards

- Cricsheet remains a historical dataset, not a live-score feed.
- Dataset attribution and the ODC-BY 1.0 license notice stay in the script/source notes.
- RSS headlines remain leads until independently checked.
- No broadcast footage or third-party music is silently downloaded or bundled.
- No generated claim is treated as a verified all-time record without suitable evidence.

## Next engineering gates

1. Add a durable scene manifest and resumable stage checkpoints before introducing expensive or fragile generation steps.
2. Add word-level timing and burned-in caption styles after verifying a compatible local speech/alignment stack on Windows and GitHub Actions.
3. Add a performance-learning loop only after real YouTube Analytics exports or API data are available; compare retention and CTR against this channel's own history.
4. Add YouTube upload as an opt-in, private-first stage after the owner configures OAuth credentials. Never publish from an unreviewed draft.
5. Add scene-level visual replacement and repair without regenerating the entire Short.

These are design references, not copied implementations. The repository's existing license and the source project's licenses should be reviewed before any code is transplanted.
