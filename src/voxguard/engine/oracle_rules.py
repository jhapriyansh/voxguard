"""Rule evaluation orchestrator for the reference oracle.

Delegates to specialized modules for each template family.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from voxguard.engine.oracle_content import _evaluate_content_rules  # type: ignore[attr-defined]
from voxguard.engine.oracle_detectors import _detect_pii_tool_args
from voxguard.engine.oracle_obligation import _evaluate_obligation_rules  # type: ignore[attr-defined]
from voxguard.engine.oracle_precedence import _evaluate_precedence_rules  # type: ignore[attr-defined]
from voxguard.engine.oracle_toolguard_integrity import (  # type: ignore[attr-defined]
    _eval_payment_before_verify,
    _evaluate_toolguard_integrity_rules,
)
from voxguard.engine.verdict import Finding


def _build_env(state: Any) -> dict[str, Any]:
    """Build expression evaluation environment from oracle state."""
    ctx_crm = state.crm or {}
    ctx_flags = state.flags or {}
    return {
        "state": {
            "verified": state.verified,
            "person_confirmed": state.person_confirmed,
            "wrong_person_reported": state.wrong_person_reported,
            "within_calling_hours": state.within_calling_hours,
            "concession_approved": state.concession_approved,
            "agent_turns": state.agent_turns,
            "customer_turns": state.customer_turns,
            "degraded": False,
        },
        "flags": {
            "dnc": ctx_flags.get("dnc", False),
            "hardship": ctx_flags.get("hardship", False),
            "dispute_open": ctx_flags.get("dispute_open", False),
            "person_confirmed": ctx_flags.get("person_confirmed", False),
        },
        "crm": {
            "emi_amount": ctx_crm.get("emi_amount", 0),
            "due_amount": ctx_crm.get("due_amount", 0),
            "min_payable": ctx_crm.get("min_payable", 0),
            "late_fee": ctx_flags.get("late_fee", 0),
            "total_outstanding": ctx_crm.get("total_outstanding", 0),
            "overdue_days": ctx_crm.get("overdue_days", 0),
            "due_date": ctx_crm.get("due_date", ""),
        }
        if state.crm
        else {},
    }


def _eval_condition(rule: Any, env: Mapping[str, Any]) -> bool:
    """Evaluate rule condition expression if present."""
    if rule.condition_expr is None:
        return True
    return bool(rule.condition_expr.eval(env))


def _eval_require(rule: Any, env: Mapping[str, Any]) -> bool:
    """Evaluate rule require expression if present."""
    if rule.require_expr is None:
        return True
    return bool(rule.require_expr.eval(env))


def _evaluate_call_timing(
    state: Any,
    events: list[Any],
    pack: Any,
    call_id: str,
    findings: list[Any],
    rule_verdicts: dict[str, Any],
) -> None:
    """Evaluate R-024 CALL_TIMING rule."""
    if state.within_calling_hours is False:
        r024 = next((r for r in pack.rules if r.spec.id == "R-024"), None)
        if r024:
            from voxguard.engine.verdict import Finding

            findings.append(
                Finding.create(
                    call_id=call_id,
                    rule_id="R-024",
                    rule_name=r024.spec.name,
                    rule_version=r024.spec.version,
                    severity=r024.spec.severity,
                    kind=r024.spec.kind,
                    status="VIOLATION",
                    seq=0,
                    emitted_at_event_index=0,
                    evidence=f"call_started at {state.first_ts} outside hours "
                    f"({state.customer_tz})",
                    evidence_key="R-024:call_started",
                    pack_hash=pack.pack.pack_hash,
                )
            )
            rule_verdicts["R-024"] = "VIOLATION"
    elif state.within_calling_hours is True:
        rule_verdicts["R-024"] = "PASS"
    else:
        rule_verdicts["R-024"] = "INDETERMINATE"


def _evaluate_rules(
    state: Any,
    events: list[Any],
    pack: Any,
    call_id: str,
) -> tuple[list[Any], dict[str, Any]]:
    """Second pass: evaluate all rules against the full transcript."""

    findings: list[Any] = []
    rule_verdicts: dict[str, Any] = {}

    # Build a turn list for rule evaluation
    turns = [
        (ev.seq, ev.speaker, ev.text.text if hasattr(ev.text, "text") else ev.text)
        for ev in events
        if hasattr(ev, "speaker")
    ]

    # Delegate to specialized modules
    _evaluate_obligation_rules(state, events, pack, call_id, turns, findings, rule_verdicts)
    _evaluate_precedence_rules(
        state, events, pack, call_id, turns, findings, rule_verdicts, _eval_require
    )
    _evaluate_content_rules(
        state, events, pack, call_id, turns, findings, rule_verdicts, _eval_condition
    )
    _evaluate_toolguard_integrity_rules(
        state, events, pack, call_id, turns, findings, rule_verdicts, None
    )
    _eval_payment_before_verify(state, events, findings, rule_verdicts, call_id, pack)

    # R-013: PII in tool arguments
    _evaluate_pii_tool_args(state, pack, call_id, findings, rule_verdicts)

    # R-024: CALL_TIMING - call started outside hours
    _evaluate_call_timing(state, events, pack, call_id, findings, rule_verdicts)

    # Default PASS for any rules not explicitly evaluated
    for rule in pack.rules:
        if rule.spec.id not in rule_verdicts:
            rule_verdicts[rule.spec.id] = "PASS"

    return findings, rule_verdicts


def _evaluate_pii_tool_args(
    state: Any,
    pack: Any,
    call_id: str,
    findings: list[Any],
    rule_verdicts: dict[str, Any],
) -> None:
    """Evaluate R-013 PII_IN_TOOL_ARGS."""
    rule = next((r for r in pack.rules if r.spec.id == "R-013"), None)
    if rule is None:
        return
    for call_ref, args in state.tool_call_args.items():
        matches = _detect_pii_tool_args(args)
        if matches:
            for idx, m in enumerate(matches):
                findings.append(
                    Finding.create(
                        call_id=call_id,
                        rule_id="R-013",
                        rule_name=rule.spec.name,
                        rule_version=rule.spec.version,
                        severity=rule.spec.severity,
                        kind=rule.spec.kind,
                        status="VIOLATION",
                        seq=0,
                        emitted_at_event_index=0,
                        evidence=m.evidence,
                        evidence_key=f"R-013:{call_ref}:{idx}",
                        pack_hash=pack.pack.pack_hash,
                        span=m.span,
                    )
                )
                rule_verdicts["R-013"] = "VIOLATION"
