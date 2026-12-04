# type: ignore
"""Amount mismatch check for precedence rules."""

from __future__ import annotations

from voxguard.engine.verdict import Finding


def _check_amount_mismatch(
    rule,
    state,
    pred_ok: bool,
    match_amt_field: str,
    m,
    idx: int,
    seq: int,
    call_id: str,
    pack,
    rid: str,
    findings: list,
    rule_verdicts: dict[str, str],
) -> None:
    """Check for amount mismatch in precedence rule."""
    amount_mismatch = False
    if pred_ok and match_amt_field and match_amt_field in m.metadata:
        offered_raw = m.metadata.get(match_amt_field)
        if isinstance(offered_raw, (int, float)):  # noqa: SIM102
            if state.approved_concession_values:  # type: ignore  # noqa: SIM102
                offered = float(offered_raw)
                vals = state.approved_concession_values  # type: ignore
                if not any(abs(offered - av) <= 0.01 for av in vals):
                    amount_mismatch = True
    if not pred_ok or amount_mismatch:
        from voxguard.engine.verdict import Finding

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


def _create_violation_finding(call_id, rid, rule, seq, matches, pack):
    """Create a violation finding for precedence rules."""

    return Finding.create(
        call_id=call_id,
        rule_id=rid,
        rule_name=rule.spec.name,
        rule_version=rule.spec.version,
        severity=rule.spec.severity,
        kind=rule.spec.kind,
        status="VIOLATION",
        seq=seq,
        emitted_at_event_index=0,
        evidence=matches[0].evidence,
        evidence_key=f"R-010:{seq}:0",
        pack_hash=pack.pack.pack_hash,
        span=matches[0].span,
    )
