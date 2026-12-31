# Autonomous Cricket Media — Claude Code project guidance

This repository produces original Hindi/Hinglish Indian-cricket YouTube Shorts and animated long-form videos.

## Use the project skills
For content work, follow these project-local skills in sequence:
- `.claude/skills/cricket-content-factory/SKILL.md`
- `.claude/skills/cricket-hook-writer/SKILL.md`
- `.claude/skills/cricket-scriptwriter/SKILL.md`
- `.claude/skills/cricket-storyboard-builder/SKILL.md`
- `.claude/skills/cricket-humanizer/SKILL.md`
- `.claude/skills/cricket-publish-copy/SKILL.md`

For a supplied reference video, also use `.claude/skills/cricket-reference-analyzer/SKILL.md`.

## Non-negotiable project constraints
- Free/open-source execution only. Keep FFmpeg, whisper.cpp, Auto-Editor, HyperFrames and Remotion available; do not add paid APIs/services.
- GitHub Actions/cloud execution must continue to work with the laptop powered off.
- Preserve existing YouTube OAuth and publishing behavior. Never expose credentials, tokens or secret values.
- Only verified cricket facts and evidence-backed source links may enter narration or overlays.
- Generate distinct story-specific scenes; avoid repeating one stock visual/scene across every Short.
- Use Hindi/Hinglish captions and preserve accessible safe areas.
- Never claim an upload succeeded without a confirmed YouTube video URL in workflow output.
- Before changing the workflow, inspect its existing steps and preserve unrelated features. Run relevant tests and inspect Actions results after changes.

The Markdown skill files guide Claude Code. The applicable editorial stages are also implemented in `backend/src/cricket_media/video/editorial.py` and called by the Short and long-form production paths. GitHub Actions executes those deterministic stages on every scheduled production run. Reference-video analysis is conditional on a reference being supplied. No external LLM is called by this zero-budget runtime.
