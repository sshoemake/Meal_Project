---
description: Merge PR only; no tag, GitHub Release, or image
agent: build
---

Load the `release-mp` skill and run the full release workflow.

Bump: no-release
Notes: $ARGUMENTS

Running this command is the approval. Once the bump is known, run the full workflow end-to-end. After local checks pass, commit, push, open the PR, merge, and finish the release without asking again. Stop only on failure or a guardrail violation.
