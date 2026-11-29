# Deployment

This repository owns the Meal Project application, Docker image, and GitHub
release workflow. UAT and production Compose, Traefik, secrets, and host
deployment are managed in the [`meal_project` directory of
`homelab_infrastructure`](https://github.com/sshoemake/homelab_infrastructure/tree/main/meal_project/).

## Build the application image

Build the production image locally without pushing it:

```bash
./scripts/build-local.sh
```

The default tag is `meal-project:local`. An alternate tag can be supplied as
the first argument, for example `./scripts/build-local.sh meal-project:test`.

After a labeled PR is merged to `main` and the release checks pass, GitHub
Actions builds the Linux ARM64 image and publishes versioned, `latest`, and
commit-SHA tags to `ghcr.io/sshoemake/meal_project`. It then creates the
matching `vX.Y.Z` Git tag and GitHub Release.

## Deploy

Follow the current UAT and production procedures in the
[`homelab_infrastructure` project](https://github.com/sshoemake/homelab_infrastructure/tree/main/meal_project/).
Do not add deployment secrets or production Compose files to this repository.

For local development, see [README.md](README.md#local-development). For
pre-merge application checks, run `./scripts/test-local.sh`.
