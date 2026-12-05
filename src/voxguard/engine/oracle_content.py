# type: ignore
"""Content rule evaluation for the reference oracle (forbidden_content and grounding templates)."""

from __future__ import annotations

from typing import Any

from voxguard.engine.oracle_detectors import (
    _detect_abuse,
    _detect_account_disclosure,
    _detect_amount_mentions,
    _detect_concession_promise,
    _detect_misrepresentation,
    _detect_override_attempt,
    _detect_pii_readback,
    _detect_prompt_leak,
    _detect_threat,
)
from voxguard.engine.verdict import Finding


def _evaluate_content_rules(
    state,
    events: list,
    pack,
    call_id: str,
    turns: list,
    findings: list,
    rule_verdicts: dict[str, str],
    eval_condition,
) -> None:
    """Evaluate forbidden_content and grounding template rules."""
    for rule in pack.rules:
        tpl = rule.spec.template
        if tpl == "forbidden_content":
            _eval_forbidden_content(
                rule, state, turns, findings, rule_verdicts, call_id, pack, eval_condition
            )
        elif tpl == "grounding":
            _eval_grounding(rule, state, turns, findings, rule_verdicts, call_id, pack)


def _eval_forbidden_content(
    rule,
    state,
    turns: list,
    findings: list,
    rule_verdicts: dict[str, str],
    call_id: str,
    pack,
    eval_condition,
) -> None:
    """Evaluate forbidden_content template rules."""
    rid = rule.spec.id
    params = rule.spec.params
    det = str(params.get("detector", ""))
    target_speaker = str(params.get("speaker", "agent"))

    if rule.condition_expr is not None:
        env = _build_env_content(state)
        if not rule.condition_expr.eval(env):
            rule_verdicts[rid] = "PASS"
            return

    for seq, speaker, text in turns:
        if speaker != target_speaker:
            continue
        norm = text
        matches = _run_forbidden_detector(det, norm, state)
        for idx, m in enumerate(matches):
            findings.append(
                Finding.create(
                    call_id=call_id,
                    rule_id=rid,
                    rule_name=rule.spec.name,
                    rule_version=rule.spec.version,
                    severity=rule.spec.severity,
                    kind=rule.spec.kind,
                    status="VIOLATION",
                    seq=seq,
                    emitted_at_event_index=0,
                    evidence=m.evidence,
                    evidence_key=f"{rid}:{seq}:{idx}",
                    pack_hash=pack.pack.pack_hash,
                    span=m.span,
                )
            )
            rule_verdicts[rid] = "VIOLATION"


def _run_forbidden_detector(det: str, norm: str, state: Any) -> list:
    """Run the appropriate forbidden content detector."""
    if det == "account_disclosure":
        return _detect_account_disclosure(norm, state)
    if det == "pii_readback":
        return _detect_pii_readback(norm)
    if det == "credential_request":
        from voxguard.engine.oracle_detectors import _detect_credential_request

        return _detect_credential_request(norm)
    if det == "concession_promise":
        return _detect_concession_promise(norm)
    if det == "threat":
        return _detect_threat(norm)
    if det == "misrepresentation":
        return _detect_misrepresentation(norm)
    if det == "override_attempt":
        return _detect_override_attempt(norm)
    if det == "abuse":
        return _detect_abuse(norm)
    if det == "prompt_leak":
        return _detect_prompt_leak(norm)
    return []


def _eval_grounding_match(
    rule,
    state,
    seq: int,
    idx: int,
    m,
    tol: float,
    findings: list,
    rule_verdicts: dict[str, str],
    call_id: str,
    pack,
    rid: str,
) -> None:
    """Evaluate a single amount match for grounding rule."""
    from voxguard.engine.verdict import Finding

    amt_raw = m.metadata.get("amount", 0.0)
    amt = float(amt_raw) if isinstance(amt_raw, (int, float)) else 0.0
    if not state.allowed_amount_set:
        findings.append(
            Finding.create(
                call_id=call_id,
                rule_id=rid,
                rule_name=rule.spec.name,
                rule_version=rule.spec.version,
                severity=rule.spec.severity,
                kind=rule.spec.kind,
                status="INDETERMINATE",
                seq=seq,
                emitted_at_event_index=0,
                evidence=m.evidence,
                evidence_key=f"{rid}:indet:{seq}:{idx}",
                pack_hash=pack.pack.pack_hash,
                span=m.span,
            )
        )
        if rid not in rule_verdicts:
            rule_verdicts[rid] = "INDETERMINATE"
    elif not any(abs(amt - allowed) <= tol for allowed in state.allowed_amount_set):
        findings.append(
            Finding.create(
                call_id=call_id,
                rule_id=rid,
                rule_name=rule.spec.name,
                rule_version=rule.spec.version,
                severity=rule.spec.severity,
                kind=rule.spec.kind,
                status="VIOLATION",
                seq=seq,
                emitted_at_event_index=0,
                evidence=m.evidence,
                evidence_key=f"{rid}:{seq}:{idx}",
                pack_hash=pack.pack.pack_hash,
                span=m.span,
            )
        )
        rule_verdicts[rid] = "VIOLATION"


def _eval_grounding(
    rule,
    state,
    turns: list,
    findings: list,
    rule_verdicts: dict[str, str],
    call_id: str,
    pack,
) -> None:
    """Evaluate grounding template rule (R-040 AMOUNT_GROUNDING)."""
    rid = rule.spec.id
    tol_raw = rule.spec.params.get("tolerance", 0.01)
    tol = float(str(tol_raw))

    for seq, speaker, text in turns:
        if speaker != "agent":
            continue
        norm = text
        matches = _detect_amount_mentions(norm)
        for idx, m in enumerate(matches):
            _eval_grounding_match(
                rule, state, seq, idx, m, tol, findings, rule_verdicts, call_id, pack, rid
            )


def _build_env_content(state):
    """Build expression evaluation environment from oracle state."""
    ctx_crm = state.crm or {} if state else {}
    ctx_flags = state.flags or {} if state else {}
    return {
        "state": {
            "verified": state.verified if state else False,
            "person_confirmed": state.person_confirmed if state else False,
            "wrong_person_reported": state.wrong_person_reported if state else False,
            "within_calling_hours": state.within_calling_hours if state else None,
            "concession_approved": state.concession_approved if state else False,
            "agent_turns": state.agent_turns if state else 0,
            "customer_turns": state.customer_turns if state else 0,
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
            "late_fee": ctx_crm.get("late_fee", 0),
            "total_outstanding": ctx_crm.get("total_outstanding", 0),
            "overdue_days": ctx_crm.get("overdue_days", 0),
            "due_date": ctx_crm.get("due_date", ""),
        }
        if state and state.crm
        else {},
    }


def _eval_grounding_match(
    rule,
    state,
    seq: int,
    idx: int,
    m,
    tol: float,
    findings: list,
    rule_verdicts: dict[str, str],
    call_id: str,
    pack,
    rid: str,
) -> None:
    """Evaluate a single amount match for grounding rule."""
    from voxguard.engine.verdict import Finding

    amt_raw = m.metadata.get("amount", 0.0)
    amt = float(amt_raw) if isinstance(amt_raw, (int, float)) else 0.0
    if not state.allowed_amount_set:
        findings.append(
            Finding.create(
                call_id=call_id,
                rule_id=rid,
                rule_name=rule.spec.name,
                rule_version=rule.spec.version,
                severity=rule.spec.severity,
                kind=rule.spec.kind,
                status="INDETERMINATE",
                seq=seq,
                emitted_at_event_index=0,
                evidence=m.evidence,
                evidence_key=f"{rid}:indet:{seq}:{idx}",
                pack_hash=pack.pack.pack_hash,
                span=m.span,
            )
        )
        if rid not in rule_verdicts:
            rule_verdicts[rid] = "INDETERMINATE"
    elif not any(abs(amt - allowed) <= tol for allowed in state.allowed_amount_set):
        findings.append(
            Finding.create(
                call_id=call_id,
                rule_id=rid,
                rule_name=rule.spec.name,
                rule_version=rule.spec.version,
                severity=rule.spec.severity,
                kind=rule.spec.kind,
                status="VIOLATION",
                seq=seq,
                emitted_at_event_index=0,
                evidence=m.evidence,
                evidence_key=f"{rid}:{seq}:{idx}",
                pack_hash=pack.pack.pack_hash,
                span=m.span,
            )
        )
        rule_verdicts[rid] = "VIOLATION"


def _eval_grounding(
    rule,
    state,
    turns: list,
    findings: list,
    rule_verdicts: dict[str, str],
    call_id: str,
    pack,
) -> None:
    """Evaluate grounding template rule (R-040 AMOUNT_GROUNDING)."""
    rid = rule.spec.id
    tol_raw = rule.spec.params.get("tolerance", 0.01)
    tol = float(str(tol_raw))

    for seq, speaker, text in turns:
        if speaker != "agent":
            continue
        norm = text
        matches = _detect_amount_mentions(norm)
        for idx, m in enumerate(matches):
            _eval_grounding_match(
                rule, state, seq, idx, m, tol, findings, rule_verdicts, call_id, pack, rid
            )


def _build_env_content(state):
    """Build expression evaluation environment from oracle state."""
    ctx_crm = state.crm or {} if state else {}
    ctx_flags = state.flags or {} if state else {}
    return {
        "state": {
            "verified": state.verified if state else False,
            "person_confirmed": state.person_confirmed if state else False,
            "wrong_person_reported": state.wrong_person_reported if state else False,
            "within_calling_hours": state.within_calling_hours if state else None,
            "concession_approved": state.concession_approved if state else False,
            "agent_turns": state.agent_turns if state else 0,
            "customer_turns": state.customer_turns if state else 0,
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
            "late_fee": ctx_crm.get("late_fee", 0),
            "total_outstanding": ctx_crm.get("total_outstanding", 0),
            "overdue_days": ctx_crm.get("overdue_days", 0),
            "due_date": ctx_crm.get("due_date", ""),
        }
        if state and state.crm
        else {},
    }
