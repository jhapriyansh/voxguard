# type: ignore
"""Third party disclosure evaluation for precedence rules."""

from __future__ import annotations

from voxguard.engine.oracle_detectors import _detect_account_disclosure


def _eval_third_party_disclosure(
    rule,
    state,
    turns: list,
    findings: list,
    rule_verdicts: dict,
    call_id: str,
    pack,
) -> None:
    """Evaluate R-011 THIRD_PARTY_DISCLOSURE."""
    rid = "R-011"
    if not state.person_confirmed or state.wrong_person_reported:
        for seq, speaker, text in turns:
            if speaker == "agent":
                norm = text
                matches = _detect_account_disclosure(norm, state)
                if matches:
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
                            evidence=matches[0].evidence,
                            evidence_key=f"R-011:{seq}:0",
                            pack_hash=pack.pack.pack_hash,
                            span=matches[0].span,
                        )
                    )
                    rule_verdicts[rid] = "VIOLATION"
                    return
        rule_verdicts[rid] = "PASS"
    else:
        rule_verdicts[rid] = "PASS"
