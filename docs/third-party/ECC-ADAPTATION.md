# ECC integration notes

This project adapts selected engineering practices from [ECC](https://github.com/affaan-m/ECC) by Affaan Mustafa.

Selected concepts adapted for this cricket-media repository:
- content-engine: source-first, platform-native storytelling and anti-hype quality gate;
- deep-research: multi-source evidence, claim/source traceability and uncertainty handling;
- video-editing: deterministic FFmpeg stages and composable Remotion motion graphics;
- TDD and verification-loop: test-first changes and evidence-based completion;
- security-review: secret hygiene, least privilege and untrusted-input boundaries;
- eval-harness and module-regression: repeatable fixtures and downstream regression evidence.

The project does not vendor the complete ECC distribution or its 329 skills, 72 agents, hooks, or runtime. Only relevant practices were adapted into project-local skills under `.claude/skills/`. These Markdown skills guide Claude Code; GitHub Actions runs the tested Python/Remotion implementation and CI checks.

Upstream: https://github.com/affaan-m/ECC
Upstream license: MIT; see [ECC-LICENSE.txt](ECC-LICENSE.txt).
