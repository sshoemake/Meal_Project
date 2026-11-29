#!/usr/bin/env bash

set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd -- "${SCRIPT_DIR}/.." && pwd)"

cd "$PROJECT_DIR"

PYTHON_VERSION="$(python -c 'import sys; print(".".join(map(str, sys.version_info[:2])))' 2>/dev/null || true)"
if [[ "$PYTHON_VERSION" != "3.15" ]]; then
    ACTIVE_VERSION="$(python --version 2>&1 || echo "Python is unavailable")"
    echo "Python 3.15 is required, but the active interpreter is ${ACTIVE_VERSION}."
    echo "A virtualenv keeps the Python version it was created with. Recreate it for Python 3.15:"
    echo "  deactivate"
    echo "  python3.15 -m venv --clear venv"
    echo "  source venv/bin/activate"
    echo "  python -m pip install -r requirements-dev.txt"
    exit 1
fi

if ! python -c 'import django' >/dev/null 2>&1; then
    echo "Django is not installed for the active Python interpreter."
    echo "Activate your project virtualenv and install requirements-dev.txt first."
    exit 1
fi

"${PROJECT_DIR}/compose/up.sh" dev
"${PROJECT_DIR}/compose/manage.sh" dev migrate --noinput

echo "Meal_Project is running at http://127.0.0.1:8000/"
echo "Press Ctrl-C to stop Django. Use ./compose/down.sh dev to stop the database."

exec "${PROJECT_DIR}/compose/manage.sh" dev runserver 127.0.0.1:8000
