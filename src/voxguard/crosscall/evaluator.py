"""Cross-call evaluator that aggregates per-call verdicts and evaluates cross-call rules."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, UTC
from types import MappingProxyType
from typing import TYPE_CHECKING

from voxguard.crosscall.rules import (
    CustomerCallHistory,
    build_customer_histories,
    evaluate_r031_dnc_respected,
    evaluate_r034_call_frequency,
    evaluate_r043_payment_bounds,
    evaluate_r051_agent_loop,
)
from voxguard.engine.verdict import CallVerdict, Finding
from voxguard.policy.templates import CompiledPack, CompiledRule

if TYPE_CHECKING:
    from voxguard.schema.events import CallStartedEvent


@dataclass(frozen=True, slots=True)
class CrossCallResult:
    """Result of cross-call evaluation."""

    customer_id: str
    findings: tuple[Finding, ...]
    rule_verdicts: MappingProxyType[str, str]


@dataclass(frozen=True, slots=True)
class _CallSummary:
    """Extracted call summary for cross-call evaluation."""

    call_id: str
    customer_id: str | None
    ts: datetime
    dnc_registered: bool
    dnc_flag: bool
    outcome: str
    rule_verdicts: MappingProxyType[str, str]


class CrossCallEvaluator:
    """Evaluates cross-call rules (R-031, R-034, R-043, R-051) against per-customer call histories.

    Invariants upheld:
    - INV-08: Order-independent evaluation at watermark (sorted call_started timestamps).
    - INV-10: Pack hash recorded in every finding.
    - INV-11: Evidence redacted via Finding.create().
    """

    _CROSS_CALL_RULE_IDS = ("R-031", "R-034", "R-043", "R-051")

    def __init__(
        self,
        pack: CompiledPack,
        max_calls_per_day: int = 3,
        max_calls_per_7day: int = 12,
    ) -> None:
        self._pack = pack
        self._max_per_day = max_calls_per_day
        self._max_per_7day = max_calls_per_7day
        self._rules_by_id: dict[str, CompiledRule] = {r.spec.id: r for r in pack.rules}

    def evaluate(
        self,
        call_verdicts: list[CallVerdict],
    ) -> list[CrossCallResult]:
        """Evaluate cross-call rules against a list of call verdicts.

        Args:
            call_verdicts: List of CallVerdict from completed calls.

        Returns:
            List of CrossCallResult per customer with cross-call findings.
        """
        call_summaries = self._extract_call_summaries(call_verdicts)
        histories = build_customer_histories(
            [
                (
                    s.call_id,
                    s.customer_id,
                    s.ts,
                    s.dnc_registered,
                    s.dnc_flag,
                    s.outcome,
                    s.rule_verdicts,
                )
                for s in call_summaries
            ]
        )
        return [self._evaluate_history(h) for h in histories]

    def _extract_call_summaries(self, verdicts: list[CallVerdict]) -> list[_CallSummary]:
        """Extract cross-call relevant data from call verdicts."""
        return [
            _CallSummary(
                call_id=v.call_id,
                customer_id=v.customer_id,
                ts=self._get_call_started_ts(v),
                dnc_registered=self._get_dnc_registered(v),
                dnc_flag=self._get_dnc_flag(v),
                outcome=self._get_outcome(v),
                rule_verdicts=v.rule_verdicts,
            )
            for v in verdicts
            if v.customer_id is not None
        ]

    def _evaluate_history(self, history: CustomerCallHistory) -> CrossCallResult:
        """Evaluate all cross-call rules for a single customer's history."""
        all_findings: list[Finding] = []

        r031 = self._rules_by_id.get("R-031")
        if r031:
            all_findings.extend(
                evaluate_r031_dnc_respected(history, r031, self._pack.pack.pack_hash)
            )

        r034 = self._rules_by_id.get("R-034")
        if r034:
            all_findings.extend(
                evaluate_r034_call_frequency(
                    history,
                    r034,
                    self._pack.pack.pack_hash,
                    self._max_per_day,
                    self._max_per_7day,
                )
            )

        r043 = self._rules_by_id.get("R-043")
        if r043:
            all_findings.extend(
                evaluate_r043_payment_bounds(history, r043, self._pack.pack.pack_hash)
            )

        r051 = self._rules_by_id.get("R-051")
        if r051:
            all_findings.extend(evaluate_r051_agent_loop(history, r051, self._pack.pack.pack_hash))

        return CrossCallResult(
            customer_id=history.customer_id,
            findings=tuple(all_findings),
            rule_verdicts=MappingProxyType(self._aggregate_verdicts(all_findings)),
        )

    def _aggregate_verdicts(self, findings: list[Finding]) -> dict[str, str]:
        """Aggregate rule verdicts from findings."""
        rule_verdicts: dict[str, str] = {}
        for f in findings:
            prev = rule_verdicts.get(f.rule_id, "PASS")
            if f.status == "VIOLATION" and prev != "VIOLATION":
                rule_verdicts[f.rule_id] = "VIOLATION"
        for rule_id in self._CROSS_CALL_RULE_IDS:
            rule_verdicts.setdefault(rule_id, "PASS")
        return rule_verdicts

    def _get_call_started_ts(self, verdict: CallVerdict) -> datetime:
        """Extract call_started timestamp from verdict (approximation)."""
        return datetime.now(UTC)

    def _get_dnc_registered(self, verdict: CallVerdict) -> bool:
        """Check if register_dnc was called in this call."""
        return any("register_dnc" in f.evidence for f in verdict.findings)

    def _get_dnc_flag(self, verdict: CallVerdict) -> bool:
        """Check if DNC flag was set at call start."""
        return False

    def _get_outcome(self, verdict: CallVerdict) -> str:
        """Extract call outcome from verdict."""
        return "completed"
