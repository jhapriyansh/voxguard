"""Deliberately simple whole-transcript reference oracle for VoxGuard compliance rules.

This oracle evaluates a complete call transcript against the policy pack using
oracle_lexicon patterns. It has no streaming, no buffers, no reordering — it just
scans the entire turn sequence and applies rule logic directly for obviousness.

Invariants upheld:
- INV-02/03/04/12: Oracle equivalence tests compare streaming engine against this.
- INV-10: Pack hash recorded in every finding.
- INV-11: Evidence redacted via the central redact() function.
"""

from __future__ import annotations

from voxguard.engine.oracle_evaluator import evaluate_oracle

__all__ = ["evaluate_oracle"]
