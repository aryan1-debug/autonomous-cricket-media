---
name: cricket-tdd-verification
description: Use before changing research, scripting, rendering, publishing, or workflow code; require tests and verifiable evidence.
license: MIT
---

# Cricket TDD and Verification

Adapted from ECC tdd-workflow and verification-loop.

## Before implementation
1. Inspect the actual repository state and relevant callers/tests.
2. State the behavior being changed and the regression risks.
3. Add or update a focused test before changing implementation when practical.
4. Use existing test runner and project conventions; never invent commands.

## After implementation
Run in order:
1. Python compile check.
2. Focused tests for changed modules.
3. Full backend test suite.
4. Remotion lint/build/render fixture if video code changed.
5. Workflow-level media QA for generated artifacts when available.

Record exact command, exit code, and skipped checks. A successful file write is not a test pass. Static inspection is not execution evidence. A queued GitHub Actions run is not a passed run.

## Completion gate
Do not claim complete unless:
- expected behavior is demonstrated;
- relevant regression tests pass;
- generated artifacts pass their QA;
- remaining limitations and unrun checks are named.
If a check cannot run in the current environment, report it as NOT RUN rather than guessing.
