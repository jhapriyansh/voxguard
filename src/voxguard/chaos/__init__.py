"""Chaos harness for VoxGuard compliance monitoring.

Injects duplicates, reordering, drops, delays, and poison events to test
invariants INV-02, INV-03, INV-04 under adverse conditions.
"""

from __future__ import annotations

from voxguard.chaos.harness import (
    ChaosConfig,
    ChaosHarness,
    inject_chaos,
)

__all__ = [
    "ChaosConfig",
    "ChaosHarness",
    "inject_chaos",
]
