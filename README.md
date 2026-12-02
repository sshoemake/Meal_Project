# Meal Project

A Django app for planning meals and managing a weekly shopping list. It runs on
Python 3.15 and PostgreSQL. This repository contains the application, local
development setup, Docker image, and release workflow. UAT and production
deployment are managed in the [`homelab_infrastructure` project](https://github.com/sshoemake/homelab_infrastructure/tree/main/meal_project/).

## Local development

Requirements: Python 3.15 and Docker Desktop.

```bash
python3.15 -m venv venv
source venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
cp compose/.env.dev.example compose/.env.dev
./scripts/run-local.sh
```

The run script starts the development PostgreSQL and pgAdmin containers,
applies migrations, and starts Django at <http://127.0.0.1:8000/>. Stop Django
with Ctrl-C and stop the containers with `./compose/down.sh dev`; database
data stays in its Docker volume. If you change Python versions, recreate the
virtual environment before reinstalling dependencies.

pgAdmin is at <http://localhost:8080/browser/>. The example credentials are
`admin@example.com` and `dev-only-change-me`. Django connects to PostgreSQL on
port 5433; pgAdmin connects to the database container using host `db` and port
5432.

For one-off Django commands, use `./compose/manage.sh dev <command>`, such as
`./compose/manage.sh dev createsuperuser`.

## Checks and local image build

Run the isolated local check suite with:

```bash
./scripts/test-local.sh
```

It recreates `.venv-test`, installs the pinned development dependencies, and
runs lint, formatting, Django and migration checks, the dependency audit, and
unit tests with coverage.

Build the production image locally without pushing it:

```bash
./scripts/build-local.sh
```

This creates `meal-project:local`. Pass an image tag as the first argument to
choose another tag.

## Releases and deployment

Pull requests to `main` run CI. Merging a PR with a `patch`, `minor`, or
`major` label requests that version bump. The release workflow reruns checks,
builds and pushes the Linux ARM64 image to GHCR, then creates a `vX.Y.Z` tag
and GitHub Release. Merged PRs without a version label do not create a release.

UAT, production Compose, Traefik, and host deployment instructions live in the
[`homelab_infrastructure` project](https://github.com/sshoemake/homelab_infrastructure/tree/main/meal_project/).

## API token check

Generate or revoke your personal API token from the profile page. The token is
shown only when generated; store it securely. The initial API endpoint is
`GET /api/v1/me/` and accepts the token as a Bearer token:

```bash
curl https://your-meal-project-host/api/v1/me/ \
  -H 'Authorization: Bearer YOUR_TOKEN'
```

It returns the authenticated account name. Use HTTPS when calling the deployed
site.

## Version reporting

The release workflow bakes the version tag into the image as
`MEAL_PROJECT_VERSION`. The running version appears in the sidebar and is
available publicly, without authentication, at `GET /api/v1/version/`:

```bash
curl https://your-meal-project-host/api/v1/version/
# {"version": "v2.4.2"}
```

Local development and local image builds report `{"version": "unknown"}` unless
`MEAL_PROJECT_VERSION` is set.

## Ideas

- Link weekly meals to days of the week.
- Add an API for adding ingredients to the shopping list, with a review queue
  for unmatched names.
