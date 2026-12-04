# type: ignore
"""Content rule evaluation for the reference oracle (forbidden_content and grounding templates)."""

from __future__ import annotations

from voxguard.engine.oracle_detectors import (
    _detect_account_disclosure,
    _detect_amount_mentions,
    _detect_concession_promise,
    _detect_pii_readback,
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
    """Evaluate forbidden_content template rules (R-012, R-014, etc.)."""
    rid = rule.spec.id
    params = rule.spec.params
    det = str(params.get("detector", ""))

    if rule.condition_expr is not None:
        env = _build_env_content(state)
        if not rule.condition_expr.eval(env):
            rule_verdicts[rid] = "PASS"
            return

    for seq, speaker, text in turns:
        if speaker != "agent":
            continue
        norm = text
        matches = []
        if det == "account_disclosure":
            matches = _detect_account_disclosure(norm, state)
        elif det == "pii_readback":
            matches = _detect_pii_readback(norm)
        elif det == "credential_request":
            from voxguard.engine.oracle_detectors import _detect_credential_request

            matches = _detect_credential_request(norm)
        elif det == "concession_promise":
            matches = _detect_concession_promise(norm)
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
