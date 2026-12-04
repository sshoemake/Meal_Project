# Meal_Project agent instructions

## Project map

- Django project: `app/` (`app/meal_project/` settings, apps under `app/<name>/`)
- Entry point: `manage.py` at the repo root
- Local verification: `./scripts/test-local.sh`
- Production image: `ghcr.io/sshoemake/meal_project`
- Version endpoint: `/api/v1/version/` (reads `MEAL_PROJECT_VERSION`)

## Local workflow

- Create a feature branch before editing. Do not edit `main` directly.
- Leave changes **uncommitted** so they can be reviewed in VS Code.
- Running `/release-mp` (or an explicit commit request) is the approval to
  commit, push, and open a PR.
- When the user runs `/release-mp`, use the `release-mp` skill. Require an
  explicit bump, then complete the commit, PR, merge, and release end-to-end
  after local checks pass without asking again.

## Verification

- Run `./scripts/test-local.sh` before requesting a release. It runs Ruff, Black, Django checks, migration checks, tests with coverage, and a dependency audit.
- Never merge with failing or pending checks.

## Release

- Release only through `.opencode/skills/release-mp/SKILL.md` and its script.
- Use `/release-mp`. Running it without a bump opens a picker;
  `/release-mp/patch`, `/release-mp/minor`, `/release-mp/major`, and
  `/release-mp/no-release` pre-select the bump.
- Apply exactly one release label: `major`, `minor`, `patch`, or `no-release`.
- `no-release` merges the PR but creates no tag, GitHub Release, or image.
- `main` is protected: changes go through a PR and must pass `checks / Lint, migrations & tests` and `check-labels`.
- Never force-push, rewrite tags, or delete releases.

## Commits

- Use Conventional Commits.
- Stage explicit reviewed files; never `git add -A`, `git add .`, or blind staging.
- Never commit `.env`, media, coverage output, virtualenvs, or generated artifacts.
