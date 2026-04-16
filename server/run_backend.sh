#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if ! command -v poetry >/dev/null 2>&1; then
  echo "Poetry not found. Please install Poetry first: https://python-poetry.org/docs/" >&2
  exit 1
fi

echo "[1/3] Updating lock file (if needed)..."
poetry lock

echo "[2/3] Installing dependencies..."
poetry install

echo "[3/3] Starting FastAPI backend..."
poetry run uvicorn app.main:app --reload --port 8000
