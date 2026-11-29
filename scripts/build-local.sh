#!/usr/bin/env bash

set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
IMAGE_TAG="${1:-meal-project:local}"

if ! command -v docker >/dev/null 2>&1; then
    echo "Docker is required to build the local application image." >&2
    exit 1
fi

echo "Building ${IMAGE_TAG}..."
docker build --tag "$IMAGE_TAG" "$PROJECT_DIR"

echo "Built ${IMAGE_TAG}. The image was not pushed."
