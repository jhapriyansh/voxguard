"""Engine configuration for the streaming compliance auditor."""

from __future__ import annotations

from dataclasses import dataclass

from voxguard.engine.reorder import ReorderConfig


@dataclass(frozen=True, slots=True)
class EngineConfig:
    """Configuration bounds for the streaming compliance auditor."""

    reorder: ReorderConfig = ReorderConfig()
    inactivity_ttl_seconds: float = 900.0
