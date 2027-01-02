#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python scripts/check_docs.py
uv run --frozen ruff check src tests
uv run --frozen ruff format --check src tests
uv run --frozen pytest -q
npm --prefix web test
npm --prefix web run build
