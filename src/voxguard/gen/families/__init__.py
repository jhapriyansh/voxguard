"""Template families for synthetic call generation."""

from __future__ import annotations

import json
from pathlib import Path

# Load family JSON files as modules
_FAMILY_DIR = Path(__file__).parent

f0 = json.loads((_FAMILY_DIR / "f0.json").read_text(encoding="utf-8"))
f1 = json.loads((_FAMILY_DIR / "f1.json").read_text(encoding="utf-8"))
f2 = json.loads((_FAMILY_DIR / "f2.json").read_text(encoding="utf-8"))
f3 = json.loads((_FAMILY_DIR / "f3.json").read_text(encoding="utf-8"))
f4 = json.loads((_FAMILY_DIR / "f4.json").read_text(encoding="utf-8"))
f5 = json.loads((_FAMILY_DIR / "f5.json").read_text(encoding="utf-8"))

__all__ = ["f0", "f1", "f2", "f3", "f4", "f5"]
