---
name: release-mp
description: Commit, push, open a PR, wait for checks, merge, and report the new Meal_Project release. Use only when the user explicitly asks to release Meal_Project.
---

# Release Meal_Project

Use this skill only when the user explicitly asks to release, ship, cut a version,
or merge Meal_Project changes. Do not use it for ordinary edits.

The mechanical work lives in:

```text
.opencode/skills/release-mp/scripts/release-mp.sh
```

## Guardrails

- Leave changes **uncommitted** until the user runs `/release-mp` or explicitly
  asks to commit. Normal development does not commit, push, or open a PR.
- Require an explicit bump: `patch`, `minor`, `major`, or `no-release`.
- Stage explicit reviewed files. Never use `git add -A` or `git add .`.
- Never commit `.env`, media, coverage output, virtualenvs, or generated artifacts.
- Never force-push, rewrite tags, or delete releases.
- Never merge with red, missing, or still-pending checks.
- Apply exactly one release label.
- Running `/release-mp` (or loading this skill) **is the approval**. After local
  checks pass, commit, push, open the PR, merge, and finish the release
  end-to-end without asking again. Stop only on failure, a guardrail violation,
  or unexpected files.

## Choosing the bump

| Bump | Use for |
|---|---|
| `patch` | Bug fixes, docs, CI, dependencies, and tooling that should still produce a versioned image |
| `minor` | Backward-compatible features |
| `major` | Breaking changes |
| `no-release` | Tooling/docs that should not create a tag, GitHub Release, or image |

`no-release` still runs the release workflow's `prepare` job, but the tag,
release, image, and checks jobs are skipped.

The Dockerfile bakes the release version into `MEAL_PROJECT_VERSION`. Any real
release therefore produces a different image than the previous one. `no-release`
produces no image at all.

## Slash commands

The project exposes these commands:

| Command | Behavior |
|---|---|
| `/release-mp` | Prompts for the bump with a picker, then runs the workflow |
| `/release-mp/patch` | Same, with `patch` pre-selected |
| `/release-mp/minor` | Same, with `minor` pre-selected |
| `/release-mp/major` | Same, with `major` pre-selected |
| `/release-mp/no-release` | Same, with `no-release` pre-selected |

Typing `/release-mp` shows the nested bump commands in the slash menu. Pressing
Enter on the bare command opens a `question` picker with the same four options.
Never infer the bump from the branch name or commit history.

## Workflow

### 1. Inspect the work

```bash
git status --short --branch
git diff
git diff --cached
git log --oneline "origin/main..HEAD"
```

- Identify the intended files.
- Confirm you are on a feature branch. If on `main`, create one.
- Draft a Conventional Commit message and a PR title/body.
- Write the PR body to a temp file **outside the repo** so it does not dirty the
  working tree.

### 2. Review the release plan (dry run)

```bash
./.opencode/skills/release-mp/scripts/release-mp.sh ship \
  --bump "<patch|minor|major|no-release>" \
  --title "<PR title>" \
  --body-file "<temp PR body path>" \
  --dry-run
```

This runs `./scripts/test-local.sh` against the working tree, reads the latest
tag, predicts the next version, and prints the plan. It does not push, create a
PR, or merge anything.

If tests fail, stop and report. Do not commit.

### 3. Continue automatically

Running `/release-mp` is the approval. Do not ask again after the dry run passes.
Continue with the commit, PR, merge, and release workflow. Only stop if a check
fails, a guardrail is violated, or the working tree contains unexpected files.

### 4. Commit the reviewed files

```bash
git add <explicit files>
git commit -m "<conventional commit message>"
git status --short
git log -1 --oneline
```

The working tree must be clean after the commit.

### 5. Ship

```bash
./.opencode/skills/release-mp/scripts/release-mp.sh ship \
  --bump "<patch|minor|major|no-release>" \
  --title "<PR title>" \
  --body-file "<temp PR body path>" \
  --yes --skip-tests
```

`--skip-tests` is correct because the dry run already tested identical content.
Omit it if anything changed after the dry run.

The script:

1. Pushes the branch.
2. Creates the PR, or reuses an open one, with exactly one release label.
3. Waits for all PR checks and stops on the first failure.
4. Squash-merges the PR.
5. Waits for the `Django Release Workflow` run for the PR head commit.
6. Verifies the new tag/GitHub Release, or verifies that `no-release` created none.
7. Switches to `main`, fast-forwards, fetches tags, and deletes the local branch.

### 6. Report

Include:

- PR URL and merge commit
- check results
- bump and new version, or "no release"
- release URL
- image tag and digest (`ghcr.io/sshoemake/meal_project:<version>` and
  `ghcr.io/sshoemake/meal_project@sha256:...`) when a release was made

## Failure handling

- **Local tests fail:** stop before committing.
- **Unexpected or dirty files:** stop and ask which files belong in the release.
- **PR check fails:** leave the PR open and report the failing check URL. Fix
  forward on the same branch.
- **Merge conflict:** stop. Rebase or merge `main`, re-run tests, and retry.
- **Release workflow fails after merge:** report the run URL. Never delete or
  recreate the tag. Re-run failed jobs for transient errors, or fix forward with
  a new PR.
- **PR already merged:** the script resumes at the release-workflow wait.
- **Timed out:** the script exits without merging when possible; inspect the PR
  state before retrying. Re-running is safe because it detects an existing PR.

## Helper commands

```bash
# Current branch, dirty state, latest tag, and next versions
./.opencode/skills/release-mp/scripts/release-mp.sh status

# Wait for an existing PR's checks without merging
./.opencode/skills/release-mp/scripts/release-mp.sh watch --pr 123
```

## Notes

- GitHub does not allow approving your own PR, so the gate is green required
  checks, not a recorded approval.
- Do not deploy to production from this skill.
- See `AGENTS.md` for the standing local workflow.
