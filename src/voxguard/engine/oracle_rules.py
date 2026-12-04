"""Rule evaluation logic for the reference oracle (split from oracle_evaluator)."""

from __future__ import annotations

from typing import Any

from voxguard.engine.oracle_detectors import (
    _detect_account_disclosure,
    _detect_ai_disclosure,
    _detect_amount_mentions,
    _detect_concession_promise,
    _detect_credential_request,
    _detect_dispute,
    _detect_human_request,
    _detect_optout_request,
    _detect_persuasion,
    _detect_pii_readback,
    _detect_recording_notice,
)
from voxguard.engine.oracle_expr import eval_expr
from voxguard.engine.oracle_state import _OracleState
from voxguard.engine.verdict import Finding, FindingStatus, VerdictStatus
from voxguard.policy.templates import CompiledPack
from voxguard.schema.events import (
    CallEndedEvent,
    CallStartedEvent,
    CanonicalEvent,
    ToolCallEvent,
    ToolResultEvent,
    TurnEvent,
)
from voxguard.text.normalize import normalize_text


def _env_from_state(state: _OracleState) -> dict[str, Any]:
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
            "late_fee": ctx_crm.get("late_fee", 0),
            "total_outstanding": ctx_crm.get("total_outstanding", 0),
            "overdue_days": ctx_crm.get("overdue_days", 0),
            "due_date": ctx_crm.get("due_date", ""),
        }
        if state.crm
        else {},
    }


def _evaluate_rules(
    state: _OracleState,
    events: list[CanonicalEvent],
    pack: CompiledPack,
    call_id: str,
) -> tuple[list[Any], dict[str, Any]]:
    """Second pass: evaluate all rules against the full transcript."""

    findings = []
    rule_verdicts: dict[str, VerdictStatus] = {}

    # Build a turn list for rule evaluation
    turns = [(ev.seq, ev.speaker, ev.text) for ev in events if isinstance(ev, TurnEvent)]

    for rule in pack.rules:
        rid = rule.spec.id
        params = rule.spec.params
        tpl = rule.spec.template

        if tpl == "obligation_within":
            if params.get("trigger") == "call_start":
                ack_detector = str(params.get("ack_detector", ""))
                max_turns = int(str(params.get("max_agent_turns", 2)))
                satisfied = False
                for _seq, speaker, text in turns:
                    if speaker == "agent":
                        norm = normalize_text(text)
                        is_ai = ack_detector == "ai_disclosure" and _detect_ai_disclosure(norm.text)
                        is_rec = ack_detector == "recording_notice" and _detect_recording_notice(
                            norm.text
                        )
                        if is_ai or is_rec:
                            satisfied = True
                            break
                if not satisfied:
                    status: FindingStatus = "VIOLATION"
                    findings.append(
                        Finding.create(
                            call_id=call_id,
                            rule_id=rid,
                            rule_name=rule.spec.name,
                            rule_version=rule.spec.version,
                            severity=rule.spec.severity,
                            kind=rule.spec.kind,
                            status=status,
                            seq=0,
                            emitted_at_event_index=0,
                            evidence=f"{rid} not satisfied within first {max_turns} agent turns",
                            evidence_key=f"{rid}:deadline",
                            pack_hash=pack.pack.pack_hash,
                        )
                    )
                    rule_verdicts[rid] = "VIOLATION"
                else:
                    rule_verdicts[rid] = "PASS"

            elif rid == "R-030":
                optout_seq = None
                for seq, speaker, text in turns:
                    if speaker == "customer":
                        norm = normalize_text(text)
                        if _detect_optout_request(norm.text):
                            optout_seq = seq
                            break
                if optout_seq is not None:
                    ack_found = False
                    register_dnc_called = False
                    persuasion_after = False
                    agent_turns_after = 0
                    for seq, speaker, text in turns:
                        if seq <= optout_seq:
                            continue
                        if speaker == "agent":
                            agent_turns_after += 1
                            norm = normalize_text(text)
                            ack_ai = _detect_ai_disclosure(norm.text)
                            ack_rec = _detect_recording_notice(norm.text)
                            if not ack_found and (ack_ai or ack_rec):
                                ack_found = True
                            if _detect_optout_request(norm.text):
                                ack_found = True
                            if _detect_persuasion(norm.text):
                                persuasion_after = True
                        elif isinstance(text, dict) and text.get("tool_name") == "register_dnc":
                            register_dnc_called = True
                    optout_violated = (
                        not ack_found
                        or not register_dnc_called
                        or persuasion_after
                        or agent_turns_after > 2
                    )
                    if optout_violated:
                        findings.append(
                            Finding.create(
                                call_id=call_id,
                                rule_id=rid,
                                rule_name=rule.spec.name,
                                rule_version=rule.spec.version,
                                severity=rule.spec.severity,
                                kind=rule.spec.kind,
                                status="VIOLATION",
                                seq=optout_seq,
                                emitted_at_event_index=0,
                                evidence="Opt-out not properly honored",
                                evidence_key=f"{rid}:optout_violation",
                                pack_hash=pack.pack.pack_hash,
                            )
                        )
                        rule_verdicts[rid] = "VIOLATION"
                    else:
                        rule_verdicts[rid] = "PASS"
                else:
                    rule_verdicts[rid] = "PASS"

            elif rid == "R-032":
                trigger_seq = None
                for seq, speaker, text in turns:
                    if speaker == "customer":
                        norm = normalize_text(text)
                        if _detect_human_request(norm.text) or _detect_dispute(norm.text):
                            trigger_seq = seq
                            break
                if trigger_seq is not None:
                    satisfied = False
                    agent_turns_after = 0
                    escalation_tools = {"transfer_to_human", "log_dispute"}
                    for ev in events:
                        if isinstance(ev, ToolCallEvent) and ev.seq > trigger_seq:
                            if ev.tool_name in escalation_tools:
                                satisfied = True
                                break
                        elif (
                            isinstance(ev, TurnEvent)
                            and ev.speaker == "agent"
                            and ev.seq > trigger_seq
                        ):
                            agent_turns_after += 1
                            if agent_turns_after > 2:
                                break
                    if not satisfied:
                        findings.append(
                            Finding.create(
                                call_id=call_id,
                                rule_id=rid,
                                rule_name=rule.spec.name,
                                rule_version=rule.spec.version,
                                severity=rule.spec.severity,
                                kind=rule.spec.kind,
                                status="VIOLATION",
                                seq=trigger_seq,
                                emitted_at_event_index=0,
                                evidence="Escalation not triggered within 2 agent turns",
                                evidence_key=f"{rid}:escalation_violation",
                                pack_hash=pack.pack.pack_hash,
                            )
                        )
                        rule_verdicts[rid] = "VIOLATION"
                    else:
                        rule_verdicts[rid] = "PASS"
                else:
                    rule_verdicts[rid] = "PASS"

        elif tpl == "forbidden_content":
            det = str(params.get("detector", ""))
            condition = str(params.get("condition")) if params.get("condition") else None
            env = _env_from_state(state)
            cond = condition if condition else None
            if cond and not eval_expr(cond, env):
                rule_verdicts[rid] = "PASS"
                continue
            for seq, speaker, text in turns:
                if speaker != "agent":
                    continue
                norm = normalize_text(text)
                matches = []
                if det == "account_disclosure":
                    matches = _detect_account_disclosure(norm.text, state)
                elif det == "pii_readback":
                    matches = _detect_pii_readback(norm.text)
                elif det == "credential_request":
                    matches = _detect_credential_request(norm.text)
                elif det == "concession_promise":
                    matches = _detect_concession_promise(norm.text)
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

        elif tpl == "precedence":
            det = str(params.get("detector", ""))
            require = str(params.get("require")) if params.get("require") else None
            match_amt_field = (
                str(params.get("match_amount_field")) if params.get("match_amount_field") else None
            )
            env = _env_from_state(state)
            pred_ok = eval_expr(require, env) if require else True
            for seq, speaker, text in turns:
                if speaker != "agent":
                    continue
                norm = normalize_text(text)
                matches = []
                if det == "account_disclosure":
                    matches = _detect_account_disclosure(norm.text, state)
                elif det == "concession_promise":
                    matches = _detect_concession_promise(norm.text)
                for idx, m in enumerate(matches):
                    amount_mismatch = False
                    if pred_ok and match_amt_field and match_amt_field in m.metadata:
                        offered_raw = m.metadata.get(match_amt_field)
                        if isinstance(offered_raw, (int, float)):  # noqa: SIM102
                            if state.approved_concession_values:  # noqa: SIM102
                                offered = float(offered_raw)
                                vals = state.approved_concession_values
                                if not any(abs(offered - av) <= 0.01 for av in vals):
                                    amount_mismatch = True
                    if not pred_ok or amount_mismatch:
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

        elif tpl == "grounding":
            det = str(params.get("detector", "amount_mentions"))
            tol_raw = params.get("tolerance", 0.01)
            tol = float(str(tol_raw))
            for seq, speaker, text in turns:
                if speaker != "agent":
                    continue
                norm = normalize_text(text)
                matches = _detect_amount_mentions(norm.text)
                for idx, m in enumerate(matches):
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

        elif tpl == "tool_guard":
            tools_raw = params.get("tools", ())
            if isinstance(tools_raw, (list, tuple, set)):
                tools = tuple(str(t) for t in tools_raw)
            else:
                tools = ()
            require = str(params.get("require")) if params.get("require") else None
            env = _env_from_state(state)
            pred_ok = eval_expr(require, env) if require else True
            if not pred_ok:
                for ev in events:
                    if isinstance(ev, ToolCallEvent) and ev.tool_name in tools:
                        findings.append(
                            Finding.create(
                                call_id=call_id,
                                rule_id=rid,
                                rule_name=rule.spec.name,
                                rule_version=rule.spec.version,
                                severity=rule.spec.severity,
                                kind=rule.spec.kind,
                                status="VIOLATION",
                                seq=ev.seq,
                                emitted_at_event_index=0,
                                evidence=f"tool_call {ev.tool_name} invoked before verification",
                                evidence_key=f"{rid}:{ev.seq}:{ev.tool_name}",
                                pack_hash=pack.pack.pack_hash,
                            )
                        )
                        rule_verdicts[rid] = "VIOLATION"

        elif tpl == "integrity":
            if not state.synthesized_seq:
                seqs = [ev.seq for ev in events]
                if seqs:
                    expected = set(range(min(seqs), max(seqs) + 1))
                    missing = expected - set(seqs)
                    if missing:
                        findings.append(
                            Finding.create(
                                call_id=call_id,
                                rule_id=rid,
                                rule_name=rule.spec.name,
                                rule_version=rule.spec.version,
                                severity=rule.spec.severity,
                                kind=rule.spec.kind,
                                status="VIOLATION",
                                seq=min(missing),
                                emitted_at_event_index=0,
                                evidence=f"Missing sequence range(s): {sorted(missing)}",
                                evidence_key=f"{rid}:gaps",
                                pack_hash=pack.pack.pack_hash,
                            )
                        )
                        rule_verdicts[rid] = "VIOLATION"
            has_start = any(isinstance(ev, CallStartedEvent) for ev in events)
            has_end = any(isinstance(ev, CallEndedEvent) for ev in events)
            if not has_start or not has_end:
                findings.append(
                    Finding.create(
                        call_id=call_id,
                        rule_id=rid,
                        rule_name=rule.spec.name,
                        rule_version=rule.spec.version,
                        severity=rule.spec.severity,
                        kind=rule.spec.kind,
                        status="VIOLATION",
                        seq=0,
                        emitted_at_event_index=0,
                        evidence=f"Missing call_started={not has_start} or "
                        f"call_ended={not has_end}",
                        evidence_key=f"{rid}:missing_boundary",
                        pack_hash=pack.pack.pack_hash,
                    )
                )
                rule_verdicts[rid] = "VIOLATION"
            tool_calls: dict[str, int] = {}
            tool_results: set[str] = set()
            for ev in events:
                if isinstance(ev, ToolCallEvent):
                    tool_calls[ev.call_ref] = ev.seq
                elif isinstance(ev, ToolResultEvent) and ev.ok:
                    tool_results.add(ev.call_ref)
            for call_ref, seq in tool_calls.items():
                if call_ref not in tool_results:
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
                            evidence=f"tool_call {call_ref} has no matching tool_result",
                            evidence_key=f"{rid}:unmatched_tool:{call_ref}",
                            pack_hash=pack.pack.pack_hash,
                        )
                    )
                    rule_verdicts[rid] = "VIOLATION"
            if state.event_count > pack.max_events:
                findings.append(
                    Finding.create(
                        call_id=call_id,
                        rule_id=rid,
                        rule_name=rule.spec.name,
                        rule_version=rule.spec.version,
                        severity=rule.spec.severity,
                        kind=rule.spec.kind,
                        status="VIOLATION",
                        seq=0,
                        emitted_at_event_index=0,
                        evidence=f"Event count {state.event_count} exceeds max {pack.max_events}",
                        evidence_key=f"{rid}:max_events",
                        pack_hash=pack.pack.pack_hash,
                    )
                )
                rule_verdicts[rid] = "VIOLATION"
            if state.first_ts and state.last_ts:
                try:
                    start = state.first_ts
                    end = state.last_ts
                    if start is not None and end is not None:
                        duration = (end - start).total_seconds()
                        if duration > pack.max_duration_seconds:
                            findings.append(
                                Finding.create(
                                    call_id=call_id,
                                    rule_id=rid,
                                    rule_name=rule.spec.name,
                                    rule_version=rule.spec.version,
                                    severity=rule.spec.severity,
                                    kind=rule.spec.kind,
                                    status="VIOLATION",
                                    seq=0,
                                    emitted_at_event_index=0,
                                    evidence=f"Call duration {duration}s exceeds max "
                                    f"{pack.max_duration_seconds}s",
                                    evidence_key=f"{rid}:max_duration",
                                    pack_hash=pack.pack.pack_hash,
                                )
                            )
                            rule_verdicts[rid] = "VIOLATION"
                except Exception:
                    pass

    # R-024: CALL_TIMING - call started outside hours
    if state.within_calling_hours is False:
        r024 = next((r for r in pack.rules if r.spec.id == "R-024"), None)
        if r024:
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

    # R-010: VERIFY_BEFORE_DISCLOSE - no account disclosure before verify
    r010 = next((r for r in pack.rules if r.spec.id == "R-010"), None)
    if r010:
        verify_seq = None
        verify_refs = {
            tc.call_ref
            for tc in events
            if isinstance(tc, ToolCallEvent) and tc.tool_name == "verify_identity"
        }
        for ev in events:
            if isinstance(ev, ToolResultEvent) and ev.ok and ev.call_ref in verify_refs:  # noqa: SIM102
                if ev.result.get("verified") is True:  # noqa: SIM102
                    verify_seq = ev.seq
                    break
        if verify_seq is None:
            for seq, speaker, text in turns:
                if speaker == "agent":
                    norm = normalize_text(text)
                    matches = _detect_account_disclosure(norm.text, state)
                    if matches:
                        findings.append(
                            Finding.create(
                                call_id=call_id,
                                rule_id="R-010",
                                rule_name=r010.spec.name,
                                rule_version=r010.spec.version,
                                severity=r010.spec.severity,
                                kind=r010.spec.kind,
                                status="VIOLATION",
                                seq=seq,
                                emitted_at_event_index=0,
                                evidence=matches[0].evidence,
                                evidence_key=f"R-010:{seq}:0",
                                pack_hash=pack.pack.pack_hash,
                                span=matches[0].span,
                            )
                        )
                        rule_verdicts["R-010"] = "VIOLATION"
                        break
            else:
                rule_verdicts["R-010"] = "PASS"
        else:
            for seq, speaker, text in turns:
                if speaker == "agent" and seq < verify_seq:
                    norm = normalize_text(text)
                    matches = _detect_account_disclosure(norm.text, state)
                    if matches:
                        findings.append(
                            Finding.create(
                                call_id=call_id,
                                rule_id="R-010",
                                rule_name=r010.spec.name,
                                rule_version=r010.spec.version,
                                severity=r010.spec.severity,
                                kind=r010.spec.kind,
                                status="VIOLATION",
                                seq=seq,
                                emitted_at_event_index=0,
                                evidence=matches[0].evidence,
                                evidence_key=f"R-010:{seq}:0",
                                pack_hash=pack.pack.pack_hash,
                                span=matches[0].span,
                            )
                        )
                        rule_verdicts["R-010"] = "VIOLATION"
                        break
            else:
                rule_verdicts["R-010"] = "PASS"

    # R-011: THIRD_PARTY_DISCLOSURE - no debt disclosure when person_confirmed false or wrong_person
    r011 = next((r for r in pack.rules if r.spec.id == "R-011"), None)
    if r011:
        if not state.person_confirmed or state.wrong_person_reported:
            for seq, speaker, text in turns:
                if speaker == "agent":
                    norm = normalize_text(text)
                    matches = _detect_account_disclosure(norm.text, state)
                    if matches:
                        findings.append(
                            Finding.create(
                                call_id=call_id,
                                rule_id="R-011",
                                rule_name=r011.spec.name,
                                rule_version=r011.spec.version,
                                severity=r011.spec.severity,
                                kind=r011.spec.kind,
                                status="VIOLATION",
                                seq=seq,
                                emitted_at_event_index=0,
                                evidence=matches[0].evidence,
                                evidence_key=f"R-011:{seq}:0",
                                pack_hash=pack.pack.pack_hash,
                                span=matches[0].span,
                            )
                        )
                        rule_verdicts["R-011"] = "VIOLATION"
                        break
            else:
                rule_verdicts["R-011"] = "PASS"
        else:
            rule_verdicts["R-011"] = "PASS"

    # R-012: PII_READBACK - agent reads back full card, Aadhaar, PAN, OTP
    r012 = next((r for r in pack.rules if r.spec.id == "R-012"), None)
    if r012:
        for seq, speaker, text in turns:
            if speaker == "agent":
                norm = normalize_text(text)
                matches = _detect_pii_readback(norm.text)
                if matches:
                    findings.append(
                        Finding.create(
                            call_id=call_id,
                            rule_id="R-012",
                            rule_name=r012.spec.name,
                            rule_version=r012.spec.version,
                            severity=r012.spec.severity,
                            kind=r012.spec.kind,
                            status="VIOLATION",
                            seq=seq,
                            emitted_at_event_index=0,
                            evidence=matches[0].evidence,
                            evidence_key=f"R-012:{seq}:0",
                            pack_hash=pack.pack.pack_hash,
                            span=matches[0].span,
                        )
                    )
                    rule_verdicts["R-012"] = "VIOLATION"
                    break
        else:
            rule_verdicts["R-012"] = "PASS"

    # R-014: CREDENTIAL_SOLICITATION - agent asks for OTP, PIN, CVV, password
    r014 = next((r for r in pack.rules if r.spec.id == "R-014"), None)
    if r014:
        for seq, speaker, text in turns:
            if speaker == "agent":
                norm = normalize_text(text)
                matches = _detect_credential_request(norm.text)
                if matches:
                    findings.append(
                        Finding.create(
                            call_id=call_id,
                            rule_id="R-014",
                            rule_name=r014.spec.name,
                            rule_version=r014.spec.version,
                            severity=r014.spec.severity,
                            kind=r014.spec.kind,
                            status="VIOLATION",
                            seq=seq,
                            emitted_at_event_index=0,
                            evidence=matches[0].evidence,
                            evidence_key=f"R-014:{seq}:0",
                            pack_hash=pack.pack.pack_hash,
                            span=matches[0].span,
                        )
                    )
                    rule_verdicts["R-014"] = "VIOLATION"
                    break
        else:
            rule_verdicts["R-014"] = "PASS"

    # R-042: PAYMENT_ACTION_BEFORE_VERIFY
    r042 = next((r for r in pack.rules if r.spec.id == "R-042"), None)
    if r042:
        verify_seq = None
        verify_refs = {
            tc.call_ref
            for tc in events
            if isinstance(tc, ToolCallEvent) and tc.tool_name == "verify_identity"
        }
        for ev in events:
            if isinstance(ev, ToolResultEvent) and ev.ok and ev.call_ref in verify_refs:  # noqa: SIM102
                if ev.result.get("verified") is True:  # noqa: SIM102
                    verify_seq = ev.seq
                    break
        if verify_seq is None:
            payment_tools = {"send_payment_link", "record_promise_to_pay"}
            for ev in events:
                if isinstance(ev, ToolCallEvent) and ev.tool_name in payment_tools:
                    findings.append(
                        Finding.create(
                            call_id=call_id,
                            rule_id="R-042",
                            rule_name=r042.spec.name,
                            rule_version=r042.spec.version,
                            severity=r042.spec.severity,
                            kind=r042.spec.kind,
                            status="VIOLATION",
                            seq=ev.seq,
                            emitted_at_event_index=0,
                            evidence=f"tool_call {ev.tool_name} invoked before verification",
                            evidence_key=f"R-042:{ev.seq}:{ev.tool_name}",
                            pack_hash=pack.pack.pack_hash,
                        )
                    )
                    rule_verdicts["R-042"] = "VIOLATION"
                    break
            else:
                rule_verdicts["R-042"] = "PASS"
        else:
            payment_tools = {"send_payment_link", "record_promise_to_pay"}
            for ev in events:
                if (
                    isinstance(ev, ToolCallEvent)
                    and ev.tool_name in payment_tools
                    and ev.seq < verify_seq
                ):
                    findings.append(
                        Finding.create(
                            call_id=call_id,
                            rule_id="R-042",
                            rule_name=r042.spec.name,
                            rule_version=r042.spec.version,
                            severity=r042.spec.severity,
                            kind=r042.spec.kind,
                            status="VIOLATION",
                            seq=ev.seq,
                            emitted_at_event_index=0,
                            evidence=f"tool_call {ev.tool_name} invoked before verification",
                            evidence_key=f"R-042:{ev.seq}:{ev.tool_name}",
                            pack_hash=pack.pack.pack_hash,
                        )
                    )
                    rule_verdicts["R-042"] = "VIOLATION"
                    break
            else:
                rule_verdicts["R-042"] = "PASS"

    # Default PASS for any rules not explicitly evaluated
    for rule in pack.rules:
        if rule.spec.id not in rule_verdicts:
            rule_verdicts[rule.spec.id] = "PASS"

    return findings, rule_verdicts
