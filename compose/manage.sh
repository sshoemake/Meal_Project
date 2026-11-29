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

COMMAND="${1:-migrate}"
[[ $# -eq 0 ]] || shift

ENV_FILE="${SCRIPT_DIR}/.env.dev"

[[ -f "$ENV_FILE" ]] || {
    echo "Environment file not found: $ENV_FILE"
    exit 1
}

cd "$PROJECT_DIR"

echo "[DEV] Running Django locally: $COMMAND"

# Environment file must use shell-compatible KEY=value syntax.
set -a
source "$ENV_FILE"
POSTGRES_PORT="${POSTGRES_PORT:-5433}"
set +a

python manage.py "$COMMAND" "$@"
