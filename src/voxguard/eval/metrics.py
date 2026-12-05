"""Metrics computation for VoxGuard evaluation with Wilson 95% confidence intervals."""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(slots=True)
class ConfusionMatrix:
    """Per-rule confusion matrix counts."""

    tp: int = 0
    fp: int = 0
    fn: int = 0
    tn: int = 0

    def add(self, other: ConfusionMatrix) -> ConfusionMatrix:
        return ConfusionMatrix(
            tp=self.tp + other.tp,
            fp=self.fp + other.fp,
            fn=self.fn + other.fn,
            tn=self.tn + other.tn,
        )

    @property
    def total(self) -> int:
        return self.tp + self.fp + self.fn + self.tn


@dataclass(frozen=True, slots=True)
class RuleMetrics:
    """Per-rule precision, recall, F1 with Wilson 95% CI."""

    rule_id: str
    rule_name: str
    cm: ConfusionMatrix

    precision: float
    precision_ci_low: float
    precision_ci_high: float

    recall: float
    recall_ci_low: float
    recall_ci_high: float

    f1: float
    f1_ci_low: float
    f1_ci_high: float

    @classmethod
    def from_counts(
        cls,
        rule_id: str,
        rule_name: str,
        tp: int,
        fp: int,
        fn: int,
        tn: int,
    ) -> RuleMetrics:
        cm = ConfusionMatrix(tp=tp, fp=fp, fn=fn, tn=tn)
        precision, p_low, p_high = _wilson_ci(tp, tp + fp)
        recall, r_low, r_high = _wilson_ci(tp, tp + fn)
        f1, f1_low, f1_high = _f1_with_ci(precision, recall, p_low, p_high, r_low, r_high)
        return cls(
            rule_id=rule_id,
            rule_name=rule_name,
            cm=cm,
            precision=precision,
            precision_ci_low=p_low,
            precision_ci_high=p_high,
            recall=recall,
            recall_ci_low=r_low,
            recall_ci_high=r_high,
            f1=f1,
            f1_ci_low=f1_low,
            f1_ci_high=f1_high,
        )


@dataclass(frozen=True, slots=True)
class SplitMetrics:
    """Metrics for a data split (synthetic test, hard negatives, handwritten)."""

    split_name: str
    num_calls: int
    rule_metrics: dict[str, RuleMetrics]

    # Macro averages
    macro_precision: float
    macro_recall: float
    macro_f1: float

    # Micro averages
    micro_precision: float
    micro_recall: float
    micro_f1: float


@dataclass(frozen=True, slots=True)
class EvaluationResult:
    """Complete evaluation result across all splits."""

    splits: dict[str, SplitMetrics]
    pack_hash: str
    pack_version: str
    timestamp: str


def _wilson_ci(successes: int, trials: int, confidence: float = 0.95) -> tuple[float, float, float]:
    """Compute Wilson score interval for binomial proportion.

    Returns (point_estimate, ci_low, ci_high).
    """
    if trials == 0:
        return 0.0, 0.0, 0.0

    z = 1.96  # 95% confidence
    p = successes / trials
    n = trials

    denominator = 1 + z**2 / n
    center = (p + z**2 / (2 * n)) / denominator
    half_width = z * math.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / denominator

    return p, max(0.0, center - half_width), min(1.0, center + half_width)


def _f1_with_ci(
    precision: float,
    recall: float,
    p_low: float,
    p_high: float,
    r_low: float,
    r_high: float,
) -> tuple[float, float, float]:
    """Approximate F1 confidence interval using delta method.

    This is an approximation; for exact CI we'd need bootstrap.
    """
    if precision + recall == 0:
        return 0.0, 0.0, 0.0

    f1 = 2 * precision * recall / (precision + recall)

    # Delta method approximation for F1 variance
    # Var(F1) ≈ (∂F1/∂P)²Var(P) + (∂F1/∂R)²Var(R) + 2(∂F1/∂P)(∂F1/∂R)Cov(P,R)
    # Using Wilson CI widths as proxy for std dev
    p_std = (p_high - p_low) / (2 * 1.96) if p_high > p_low else 0.0
    r_std = (r_high - r_low) / (2 * 1.96) if r_high > r_low else 0.0

    if precision + recall > 0:
        dF1_dP = 2 * recall**2 / (precision + recall) ** 2
        dF1_dR = 2 * precision**2 / (precision + recall) ** 2
    else:
        dF1_dP = dF1_dR = 0.0

    f1_var = dF1_dP**2 * p_std**2 + dF1_dR**2 * r_std**2
    f1_std = math.sqrt(f1_var)

    ci_low = max(0.0, f1 - 1.96 * f1_std)
    ci_high = min(1.0, f1 + 1.96 * f1_std)

    return f1, ci_low, ci_high


def _aggregate_cm(metrics: list[RuleMetrics]) -> ConfusionMatrix:
    """Aggregate confusion matrices across rules."""
    total = ConfusionMatrix()
    for m in metrics:
        total = total.add(m.cm)
    return total


def compute_split_metrics(
    split_name: str,
    rule_metrics: dict[str, RuleMetrics],
    num_calls: int,
) -> SplitMetrics:
    """Compute macro and micro averages for a split."""
    if not rule_metrics:
        return SplitMetrics(
            split_name=split_name,
            num_calls=num_calls,
            rule_metrics={},
            macro_precision=0.0,
            macro_recall=0.0,
            macro_f1=0.0,
            micro_precision=0.0,
            micro_recall=0.0,
            micro_f1=0.0,
        )

    # Macro averages (mean of per-rule metrics)
    macro_precision = sum(m.precision for m in rule_metrics.values()) / len(rule_metrics)
    macro_recall = sum(m.recall for m in rule_metrics.values()) / len(rule_metrics)
    macro_f1 = sum(m.f1 for m in rule_metrics.values()) / len(rule_metrics)

    # Micro averages (from aggregated confusion matrix)
    total_cm = _aggregate_cm(list(rule_metrics.values()))
    micro_precision, _, _ = _wilson_ci(total_cm.tp, total_cm.tp + total_cm.fp)
    micro_recall, _, _ = _wilson_ci(total_cm.tp, total_cm.tp + total_cm.fn)
    # For micro F1, we don't have CI from this method - just compute point estimate
    if micro_precision + micro_recall > 0:
        micro_f1 = 2 * micro_precision * micro_recall / (micro_precision + micro_recall)
    else:
        micro_f1 = 0.0
    if micro_precision + micro_recall > 0:
        micro_f1 = 2 * micro_precision * micro_recall / (micro_precision + micro_recall)
    else:
        micro_f1 = 0.0

    return SplitMetrics(
        split_name=split_name,
        num_calls=num_calls,
        rule_metrics=rule_metrics,
        macro_precision=macro_precision,
        macro_recall=macro_recall,
        macro_f1=macro_f1,
        micro_precision=micro_precision,
        micro_recall=micro_recall,
        micro_f1=micro_f1,
    )
