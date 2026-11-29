
# Meal Project

Django based application for shopping and meal planning.

## Tech Stack

- **Language:** Python 3 (development and runtime)
- **Framework:** Django (server-side web framework)
- **Database:** PostgreSQL 18 (containerized)
- **Containerization:** Docker, Docker Compose
- **Container registry:** GitHub Container Registry (ghcr.io) for published app images
- **Frontend:** Django templates with static CSS/JS
- **Testing:** Django test runner (`python manage.py test`)
- **Packaging & deps:** pip, `requirements.txt`, virtualenv


# Local Development

1. Clone the project and enter its directory.

2. Create and activate a virtual environment:

  ```bash
  python3.15 -m venv venv
  source venv/bin/activate
  ```

An existing virtual environment stays on the Python version it was created
with. After changing Python versions, deactivate it and recreate it with
`python3.15 -m venv --clear venv`, then reinstall the development dependencies.

3. Install the development dependencies:

  ```bash
  python -m pip install --upgrade pip
  pip install -r requirements-dev.txt
  ```

4. Create the local environment file on first setup:

  ```bash
  cp compose/.env.dev.example compose/.env.dev
  ```

5. Start the local app:

  ```bash
  ./scripts/run-local.sh
  ```

The script starts the development PostgreSQL and pgAdmin containers, applies
migrations, and runs Django at http://127.0.0.1:8000/. Press Ctrl-C to stop the
web server, then stop the containers with `./compose/down.sh dev`. Database
data remains in its Docker volume.

For one-off Django commands, use `./compose/manage.sh dev <command>`, for
example `./compose/manage.sh dev createsuperuser`.

## pgAdmin

Open http://localhost:8080/browser/. The defaults are `admin@example.com` and
`dev-only-change-me` (override them in `compose/.env.dev`). When adding a
server, use host `db`, port `5432`, and the PostgreSQL username/password from
`compose/.env.dev`. Django connects to PostgreSQL on `localhost:5433`; this
avoids colliding with other local PostgreSQL services on the default port.

## Stop the development database

`./compose/down.sh dev` stops the containers and preserves the database volume.
The helper intentionally refuses volume deletion; remove development data
through Docker's volume management only when you deliberately want a reset.

## Remove the virtual environment

```bash
deactivate
rm -rf venv
```

# Run tests
  
  ```bash
  python manage.py test
  python manage.py check
  python manage.py shell
  ```

# Deploy/config checks (mirrors CI)

Runs Django's deployment checklist against the production settings so you can
catch issues locally before they fail the `Deploy checks` step in CI. The
throwaway secret key is generated per-run — the check validates the config
shape, not your real key.

  ```bash
  DJANGO_SETTINGS_MODULE=app.meal_project.settings.prod \
  DJANGO_SECRET_KEY="$(openssl rand -hex 32)" \
  DJANGO_ALLOWED_HOSTS=sshoemake.com \
  DJANGO_CSRF_TRUSTED_ORIGINS=sshoemake.com \
  python manage.py check --deploy --fail-level WARNING
  ```

The security settings it verifies are env-overridable with secure defaults in
`app/meal_project/settings/prod.py` (see the `DJANGO_*` variables there), e.g.
`DJANGO_DEBUG`, `DJANGO_SESSION_COOKIE_SECURE`,
`DJANGO_SECURE_SSL_REDIRECT`, `DJANGO_SECURE_HSTS_SECONDS`.

# How to release

Releases are automatic — merge into `main` any PR carrying a version label and
the release workflow builds and pushes the Docker image, then creates the
release tag and GitHub Release.

Label → version bump (from the latest `vX.Y.Z` tag):

  ```text
  major  →  v3.0.0
  minor  →  v2.3.0
  patch  →  v2.2.5
  ```

Rules:

- A merged PR with **no** version label does not trigger a release.
- If multiple version labels are present, `major` wins over `minor` over `patch`.
- CI checks (lint, tests, coverage, deploy checks) run before a release is created.

Steps:

1. Create the labels once (repo Settings → Labels, or the CLI):
   `gh label create major && gh label create minor && gh label create patch`
2. Open a PR to `main` from your feature branch and add the matching label
   (`patch` for a fix, `minor` for a feature, `major` for breaking changes).
3. Merge the PR. Checks run, the image is pushed, and the tag + Release are
   created automatically.

This repository owns the app, image build, and release. UAT/production Compose,
Traefik integration, and host deployment are managed in the
`homelab_infrastructure` repository under `meal_project/`.

# Run Linting

  ```bash
  ruff check .
  ```

# Test Coverage

  ```bash
  coverage run manage.py test
  coverage html
  Open in Browser: htmlcov/index.html
  ```

# Product Backlog

Link weekly meals to days of the week
API Token associated to registered User
API to add ingredients to shopping list
