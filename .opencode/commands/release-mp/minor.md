---
description: Backward-compatible feature release
agent: build
---

Load the `release-mp` skill and run the full release workflow.

Bump: minor
Notes: $ARGUMENTS

Running this command is the approval. Once the bump is known, run the full workflow end-to-end. After local checks pass, commit, push, open the PR, merge, and finish the release without asking again. Stop only on failure or a guardrail violation.
