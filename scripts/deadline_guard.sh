#!/usr/bin/env bash
set -euo pipefail

# Hard submission cutoff: Sunday 6 December 2026, 17:00:00 IST (UTC+05:30).
python3 - <<'PY'
from datetime import datetime
from zoneinfo import ZoneInfo
import sys

tz = ZoneInfo("Asia/Kolkata")
now = datetime.now(tz)
freeze = datetime(2026, 12, 6, 13, 0, 0, tzinfo=tz)
cutoff = datetime(2026, 12, 6, 17, 0, 0, tzinfo=tz)

print(f"[deadline_guard] Current IST: {now.strftime('%Y-%m-%d %H:%M:%S %Z')}")
if now > cutoff:
    print(
        "[deadline_guard] ERROR: Past hard cutoff (2026-12-06 17:00:00 IST). "
        "Pushing after the cutoff triggers automatic disqualification.",
        file=sys.stderr,
    )
    sys.exit(1)

remaining_cutoff = cutoff - now
remaining_freeze = freeze - now
print(
    f"[deadline_guard] OK: {int(remaining_cutoff.total_seconds() // 3600)}h "
    f"{int((remaining_cutoff.total_seconds() % 3600) // 60)}m until hard cutoff "
    f"({int(remaining_freeze.total_seconds() // 3600)}h "
    f"{int((remaining_freeze.total_seconds() % 3600) // 60)}m until internal freeze)."
)
PY
