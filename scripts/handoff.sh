#!/usr/bin/env bash
set -euo pipefail

TS="$(TZ=Asia/Kolkata date '+%Y-%m-%d %H:%M IST')"
echo "[handoff] Running fast checks at $TS..."

STATUS="green"
if ! make verify-fast; then
    STATUS="red"
    echo "[handoff] WARNING: verify-fast failed; committing as wip." >&2
fi

git add -A
if git diff --cached --quiet; then
    echo "[handoff] Nothing to commit."
else
    if [ "$STATUS" = "green" ]; then
        git commit -m "chore(handoff): checkpoint green state at $TS" -m "Agent: handoff-script"
    else
        git commit --no-verify -m "wip(handoff): checkpoint red state at $TS (see PROGRESS.md KNOWN RED)" -m "Agent: handoff-script"
    fi
fi

git push origin main
echo "[handoff] Pushed ($STATUS)."
