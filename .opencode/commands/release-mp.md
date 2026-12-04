---
description: "Release Meal_Project (pick bump: no-release/patch/minor/major)"
agent: build
---

Load the `release-mp` skill and run the full release workflow.

Input: $ARGUMENTS

Parse the input: if its first word is exactly one of `patch`, `minor`, `major`, or `no-release`, use that as the bump and the rest as notes. Otherwise treat the entire input as notes.

If no valid bump was found, use the `question` tool to ask the user to pick one. Offer exactly these options in this order:
- `no-release` — Merge PR only; no tag, GitHub Release, or image (Recommended for tooling/infra-only changes)
- `patch` — Bug fix / docs / CI / tooling versioned release
- `minor` — Backward-compatible feature release
- `major` — Breaking change release

Do not guess the bump. Running this command is the approval. Once the bump is known, run the full workflow end-to-end. After local checks pass, commit, push, open the PR, merge, and finish the release without asking again. Stop only on failure or a guardrail violation.
