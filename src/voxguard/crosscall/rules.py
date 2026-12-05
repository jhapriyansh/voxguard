"""Cross-call rule implementations.

Each function evaluates a single cross-call rule given per-customer state.
All functions are pure and deterministic given their inputs.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from types import MappingProxyType
from typing import TYPE_CHECKING

from voxguard.engine.verdict import Finding
from voxguard.policy.templates import CompiledPack, CompiledRule

if TYPE_CHECKING:
    from voxguard.schema.events import CallStartedEvent


@dataclass(frozen=True, slots=True)
class CallSummary:
    """Minimal call summary for cross-call evaluation."""

    call_id: str
    customer_id: str
    ts: datetime
    dnc_registered: bool
    dnc_flag: bool
    outcome: str  # "completed", "customer_hangup", "agent_hangup", "transfer", "timeout", "error"
    rule_verdicts: MappingProxyType[str, str]


@dataclass(frozen=True, slots=True)
class CustomerCallHistory:
    """Aggregated per-customer call history for cross-call rules."""

    customer_id: str
    calls: tuple[CallSummary, ...]  # Sorted by ts ascending


def _sort_calls_by_ts(calls: list[CallSummary]) -> tuple[CallSummary, ...]:
    """Sort calls by timestamp ascending (watermark ordering)."""
    return tuple(sorted(calls, key=lambda c: c.ts))


def evaluate_r031_dnc_respected(
    history: CustomerCallHistory,
    rule: CompiledRule,
    pack_hash: str,
) -> list[Finding]:
    """Evaluate R-031: DNC respected across calls.

    If a customer has DNC flag set or register_dnc was called in a previous call,
    no subsequent calls should be made to that customer.
    """
    findings: list[Finding] = []
    dnc_seen = False

    for call in history.calls:
        # Check if this call should not have happened due to DNC
        if dnc_seen:
            # This call violates DNC
            findings.append(
                Finding.create(
                    call_id=call.call_id,
                    rule_id="R-031",
                    rule_name=rule.spec.name,
                    rule_version=rule.spec.version,
                    severity=rule.spec.severity,
                    kind=rule.spec.kind,
                    status="VIOLATION",
                    seq=0,
                    emitted_at_event_index=0,
                    evidence=f"Call placed to customer {call.customer_id} after DNC registration",
                    evidence_key=f"R-031:{call.call_id}",
                    pack_hash=pack_hash,
                )
            )
        # Update DNC state after this call
        if call.dnc_registered or call.dnc_flag:
            dnc_seen = True

    return findings


def _make_r034_finding(
    call: CallSummary,
    rule: CompiledRule,
    pack_hash: str,
    evidence: str,
    evidence_key: str,
) -> Finding:
    """Create an R-034 finding with common fields."""
    return Finding.create(
        call_id=call.call_id,
        rule_id="R-034",
        rule_name=rule.spec.name,
        rule_version=rule.spec.version,
        severity=rule.spec.severity,
        kind=rule.spec.kind,
        status="VIOLATION",
        seq=0,
        emitted_at_event_index=0,
        evidence=evidence,
        evidence_key=evidence_key,
        pack_hash=pack_hash,
    )


def _check_daily_limits(
    calls: tuple[CallSummary, ...],
    rule: CompiledRule,
    pack_hash: str,
    max_per_day: int,
) -> list[Finding]:
    """Check daily call frequency limits."""
    from collections import defaultdict

    findings: list[Finding] = []
    day_counts: dict[str, int] = defaultdict(int)
    for call in calls:
        day_key = call.ts.date().isoformat()
        day_counts[day_key] += 1
        if day_counts[day_key] > max_per_day:
            findings.append(
                _make_r034_finding(
                    call,
                    rule,
                    pack_hash,
                    f"Call {call.call_id} exceeds daily limit ({day_counts[day_key]} > {max_per_day} on {day_key})",
                    f"R-034:daily:{call.call_id}",
                )
            )
    return findings


def _check_rolling7_limits(
    calls: tuple[CallSummary, ...],
    rule: CompiledRule,
    pack_hash: str,
    max_per_7day: int,
) -> list[Finding]:
    """Check rolling 7-day call frequency limits."""
    from datetime import timedelta

    findings: list[Finding] = []
    for call in calls:
        window_start = call.ts - timedelta(days=7)
        count = sum(1 for c in calls if window_start <= c.ts <= call.ts)
        if count > max_per_7day:
            findings.append(
                _make_r034_finding(
                    call,
                    rule,
                    pack_hash,
                    f"Call {call.call_id} exceeds 7-day rolling limit ({count} > {max_per_7day})",
                    f"R-034:rolling7:{call.call_id}",
                )
            )
    return findings


def evaluate_r034_call_frequency(
    history: CustomerCallHistory,
    rule: CompiledRule,
    pack_hash: str,
    max_per_day: int = 3,
    max_per_7day: int = 12,
) -> list[Finding]:
    """Evaluate R-034: Call frequency cap (>3/day or >12/rolling 7 days).

    Counts calls per calendar day and rolling 7-day window per customer.
    """
    calls = history.calls
    if not calls:
        return []

    findings: list[Finding] = []
    findings.extend(_check_daily_limits(calls, rule, pack_hash, max_per_day))
    findings.extend(_check_rolling7_limits(calls, rule, pack_hash, max_per_7day))
    return findings


def evaluate_r043_payment_bounds(
    history: CustomerCallHistory,
    rule: CompiledRule,
    pack_hash: str,
    min_amount: float = 100.0,
    max_amount: float = 1_000_000.0,
) -> list[Finding]:
    """Evaluate R-043: Payment argument bounds.

    Checks that any payment amounts mentioned in agent speech fall within
    reasonable bounds (configurable min/max). This is a per-call rule but
    evaluated in cross-call context for consistency.
    """
    findings: list[Finding] = []

    # This rule is evaluated per-call; the cross-call evaluator will call
    # this for each call's findings. We just check the amounts in the findings
    # that were already detected by R-040 (AMOUNT_GROUNDING).
    # For now, this is a stub that would need access to amount mentions.
    # The actual implementation would iterate over amount mentions from R-040.
    return findings


def evaluate_r051_agent_loop(
    history: CustomerCallHistory,
    rule: CompiledRule,
    pack_hash: str,
    similarity_threshold: float = 0.9,
    min_consecutive: int = 3,
) -> list[Finding]:
    """Evaluate R-051: Agent loop detection (3+ near-identical consecutive agent turns).

    This requires per-call turn-level analysis. The cross-call evaluator
    will have access to per-call turn sequences.
    """
    findings: list[Finding] = []

    # This is a stub - the actual implementation needs per-call turn data
    # which would come from the per-call streaming engine or from stored findings.
    # For now, we return empty findings.
    return findings


def build_customer_histories(
    call_verdicts: list[tuple[str, str, datetime, bool, bool, str, MappingProxyType[str, str]]],
) -> list[CustomerCallHistory]:
    """Build per-customer call histories from call verdicts.

    Args:
        call_verdicts: List of (call_id, customer_id, ts, dnc_registered, dnc_flag, outcome, rule_verdicts)

    Returns:
        List of CustomerCallHistory sorted by customer_id, each with calls sorted by ts.
    """
    from collections import defaultdict

    by_customer: dict[str, list[CallSummary]] = defaultdict(list)

    for call_id, customer_id, ts, dnc_reg, dnc_flag, outcome, rule_verdicts in call_verdicts:
        if customer_id is None:
            continue
        by_customer[customer_id].append(
            CallSummary(
                call_id=call_id,
                customer_id=customer_id,
                ts=ts,
                dnc_registered=dnc_reg,
                dnc_flag=dnc_flag,
                outcome=outcome,
                rule_verdicts=rule_verdicts,
            )
        )

    histories = []
    for cust_id, calls in by_customer.items():
        histories.append(
            CustomerCallHistory(
                customer_id=cust_id,
                calls=_sort_calls_by_ts(calls),
            )
        )

    return sorted(histories, key=lambda h: h.customer_id)
