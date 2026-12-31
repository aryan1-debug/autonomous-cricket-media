---
name: cricket-content-factory
description: Orchestrate an original daily Hindi Indian-cricket Shorts and long-form production brief from verified research through hook, script, storyboard, captions, render checks and publishing metadata.
---

# Cricket Content Factory

Use this for every automated content batch. This is a project adaptation inspired by Ootto-AI/claude-content-skills (MIT); it is designed for this repository's free, cloud-run YouTube pipeline, not Instagram lead generation.

## Required context
- Use only research records and source URLs already validated by the cricket research pipeline.
- Audience: Indian cricket fans; language: natural spoken Hindi/Hinglish.
- Formats: vertical Shorts and landscape animated long-form.
- Preserve the free toolchain: FFmpeg, whisper.cpp, Auto-Editor, HyperFrames and Remotion. Never introduce paid APIs/services.
- Publishing remains the existing YouTube workflow. Never claim an upload unless logs expose its actual YouTube URL.

## Sequence
1. **Research**: select a distinct India-related cricket angle; check topic history to avoid repeats. Separate verified facts from interpretation.
2. **Reference study**: if a reference video is supplied, inspect opening frames, transcript, beat timing, camera movement, character acting, transitions and sound cues. Learn technique only; do not copy its script, character designs, footage or branding.
3. **Goal + hook**: choose one audience response (curiosity, surprise, nostalgia, debate, learning). Create 5 hooks; choose the strongest with reasons.
4. **Script**: write original Hindi/Hinglish narration. Every statistic, date, quote and claim must be supported by a source. Mark uncertainty; omit unsupported specifics.
5. **Storyboard**: map every narration beat to a distinct animated scene, character action, environment, camera move, on-screen text and approximate duration. No repeated generic scene across unrelated videos.
6. **Build**: output a render-ready scene plan for Remotion/HyperFrames; use FFmpeg for final mux/edit and whisper.cpp for timed captions where configured. Keep fallback paths working.
7. **Metadata**: write a concise title, description, source credits, relevant tags and thumbnail concept. No fake comment-to-DM promise.
8. **QA**: validate facts, Hindi readability, subtitle timing, audio/video duration, aspect ratio, visual variety, no frozen opening and no accidental reused scene.
9. **Publish**: use existing YouTube credentials only. Keep secrets masked. Record published URL only after YouTube confirms it.

## Hook and retention rules
- First frame already contains a recognizable cricket action and motion; no black frame, logo intro or static title card.
- Show the hook visually within the first 1.5 seconds; the first spoken word begins promptly.
- Re-hook at natural story turns; escalate toward a real final payoff.
- Every spoken line has a matching visual; change scene/action with the narration.
- Rotate angles: result-first, mystery, tactical breakdown, underdog, rivalry, nostalgia, statistical surprise and fan POV.
- The ending must deliver the promise made in the opening.

## Deliverables
Return structured JSON or Markdown containing: evidence, chosen angle, 5 hooks, final script, beat-by-beat storyboard, visual asset plan, subtitle text, metadata, QA checklist and any blocker. Do not invent data or report successful publishing prematurely.
