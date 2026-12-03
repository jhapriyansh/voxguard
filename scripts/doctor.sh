#!/usr/bin/env bash
set -euo pipefail

echo "[doctor] Checking repository and toolchain..."

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    echo "[doctor] ERROR: Not inside a git repository." >&2
    exit 1
fi

git config core.hooksPath .githooks
git config pull.rebase true
git config push.autoSetupRemote true
chmod +x .githooks/* scripts/*.sh 2>/dev/null || true

echo "[doctor] Git branch: $(git branch --show-current)"
echo "[doctor] Git remote origin: $(git remote get-url origin 2>/dev/null || echo 'MISSING')"
echo "[doctor] Hooks path: $(git config core.hooksPath)"

if [ -x ".venv/bin/python" ]; then
    PY=".venv/bin/python"
else
    PY="$(command -v python3)"
fi
echo "[doctor] Python: $($PY --version)"

for tool in ruff mypy pytest; do
    if [ -x ".venv/bin/$tool" ]; then
        echo "[doctor] $tool: .venv/bin/$tool"
    elif command -v "$tool" >/dev/null 2>&1; then
        echo "[doctor] $tool: $(command -v "$tool")"
    else
        echo "[doctor] WARNING: $tool not found yet (run 'make setup')." >&2
    fi
done

if command -v docker >/dev/null 2>&1; then
    echo "[doctor] docker: $(docker --version)"
else
    echo "[doctor] WARNING: docker not found." >&2
fi

bash scripts/deadline_guard.sh
echo "[doctor] All checks passed."
