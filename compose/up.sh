#!/usr/bin/env bash

set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd -- "${SCRIPT_DIR}/.." && pwd)"

ENV="${1:-dev}"
[[ $# -eq 0 ]] || shift

[[ "$ENV" == "dev" ]] || {
    echo "Only the dev environment is managed by this repository."
    echo "UAT and production deployment are managed in homelab_infrastructure."
    exit 1
}

ENV_FILE="${SCRIPT_DIR}/.env.dev"
COMPOSE_FILE="${SCRIPT_DIR}/docker-compose.dev.yml"

[[ -f "$ENV_FILE" ]] || {
    echo "Environment file not found: $ENV_FILE"
    exit 1
}

[[ -f "$COMPOSE_FILE" ]] || {
    echo "Compose file not found: $COMPOSE_FILE"
    exit 1
}

cd "$PROJECT_DIR"

echo "Starting Meal_Project ($ENV)..."

docker compose \
    --project-name meal-project-dev \
    --project-directory "$PROJECT_DIR" \
    --env-file "$ENV_FILE" \
    -f "$COMPOSE_FILE" \
    up -d --wait "$@"

echo "Meal_Project ($ENV) started."
