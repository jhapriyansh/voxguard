"""Cross-call rule evaluation module.

Implements rules that require state across multiple calls for the same customer:
- R-031: DNC respected across calls
- R-034: Call frequency cap (>3/day or >12/rolling 7 days)
- R-043: Payment argument bounds
- R-051: Agent loop detection (3+ near-identical consecutive agent turns)
"""

from __future__ import annotations

from voxguard.crosscall.evaluator import CrossCallEvaluator
from voxguard.crosscall.rules import (
    evaluate_r031_dnc_respected,
    evaluate_r034_call_frequency,
    evaluate_r043_payment_bounds,
    evaluate_r051_agent_loop,
)

__all__ = [
    "CrossCallEvaluator",
    "evaluate_r031_dnc_respected",
    "evaluate_r034_call_frequency",
    "evaluate_r043_payment_bounds",
    "evaluate_r051_agent_loop",
]
