"""Evaluation module for VoxGuard."""

from .harness import print_summary_table, run_evaluation, write_json_metrics
from .metrics import (
    ConfusionMatrix,
    EvaluationResult,
    RuleMetrics,
    SplitMetrics,
    compute_split_metrics,
)

__all__ = [
    "ConfusionMatrix",
    "EvaluationResult",
    "RuleMetrics",
    "SplitMetrics",
    "compute_split_metrics",
    "run_evaluation",
    "print_summary_table",
    "write_json_metrics",
]
