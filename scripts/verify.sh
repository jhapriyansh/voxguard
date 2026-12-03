#!/usr/bin/env bash
set -euo pipefail

if [ -x ".venv/bin/python" ]; then
    PYTHON=".venv/bin/python"
    RUFF=".venv/bin/ruff"
    MYPY=".venv/bin/mypy"
    PYTEST=".venv/bin/pytest"
else
    PYTHON="$(command -v python3)"
    RUFF="$(command -v ruff)"
    MYPY="$(command -v mypy)"
    PYTEST="$PYTHON -m pytest"
fi

echo "[verify] 1/5 ruff check..."
"$RUFF" check src tests scripts

echo "[verify] 2/5 ruff format check..."
"$RUFF" format --check src tests scripts

echo "[verify] 3/5 mypy --strict src..."
"$MYPY" --strict src

echo "[verify] 4/5 policy-lint..."
if [ -f "src/voxguard/policy/packs/lending_voice_v1.yaml" ]; then
    "$PYTHON" -m voxguard policy-lint
else
    echo "[verify] (policy pack not created yet; skipping policy-lint until M2)"
fi

echo "[verify] 5/5 pytest quick suite..."
"$PYTEST" -m "not slow and not perf"

echo "[verify] GREEN."
