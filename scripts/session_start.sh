#!/usr/bin/env bash
set -euo pipefail

echo "=== VoxGuard Session Start ==="
TZ=Asia/Kolkata date
bash scripts/deadline_guard.sh
echo "--- Git Status ---"
git status -s
echo "--- Recent Commits ---"
git log --oneline -15
echo "--- PROGRESS.md ---"
head -n 20 docs/agent/PROGRESS.md
echo "--- Last Sessions ---"
tail -n 10 docs/agent/SESSIONS.md
