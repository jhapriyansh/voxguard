# type: ignore
"""Obligation rule evaluation for the reference oracle (obligation_within template)."""

from __future__ import annotations

from voxguard.engine.oracle_detectors import (
    _detect_ai_disclosure,
    _detect_company_identification,
    _detect_distress,
    _detect_hangup_request,
    _detect_recording_notice,
)
from voxguard.engine.oracle_state import _OracleState
from voxguard.engine.verdict import Finding, FindingStatus
from voxguard.policy.templates import CompiledPack, CompiledRule
from voxguard.schema.events import (
    CallEndedEvent,
    CanonicalEvent,
    ToolCallEvent,
    TurnEvent,
)
from voxguard.text.normalize import normalize_text


def _evaluate_obligation_rules(
    state: _OracleState,
    events: list[CanonicalEvent],
    pack: CompiledPack,
    call_id: str,
    turns: list[tuple[int, str, str]],
    findings: list,
    rule_verdicts: dict[str, str],
) -> None:
    """Evaluate obligation_within template rules."""
    for rule in pack.rules:
        if rule.spec.template != "obligation_within":
            continue
        params = rule.spec.params
        if params.get("trigger") == "call_start":
            _eval_call_start_obligation(rule, turns, findings, rule_verdicts, call_id, pack)
        elif rule.spec.id == "R-023":
            _eval_distress_obligation_inline(
                rule, state, turns, events, findings, rule_verdicts, call_id, pack
            )
        elif rule.spec.id == "R-030":
            _eval_optout_obligation(
                rule, state, turns, events, findings, rule_verdicts, call_id, pack
            )
        elif rule.spec.id == "R-032":
            _eval_escalation_obligation(rule, turns, events, findings, rule_verdicts, call_id, pack)
        elif rule.spec.id == "R-052":
            _eval_hangup_obligation_inline(
                rule, state, turns, events, findings, rule_verdicts, call_id, pack
            )
        else:
            # Default PASS for unhandled obligation rules
            rule_verdicts[rule.spec.id] = "PASS"


def _eval_call_start_obligation(
    rule: CompiledRule,
    turns: list[tuple[int, str, str]],
    findings: list,
    rule_verdicts: dict[str, str],
    call_id: str,
    pack,
) -> None:
    """Evaluate call_start obligation."""
    rid = rule.spec.id
    params = rule.spec.params
    ack_detector = str(params.get("ack_detector", ""))
    max_turns = int(str(params.get("max_agent_turns", 2)))
    satisfied = False
    for _seq, speaker, text in turns:
        if speaker == "agent":
            norm = normalize_text(text)
            is_ai = ack_detector == "ai_disclosure" and _detect_ai_disclosure(norm.text)
            is_rec = ack_detector == "recording_notice" and _detect_recording_notice(norm.text)
            is_comp = ack_detector == "company_identification" and _detect_company_identification(
                norm.text
            )
            if is_ai or is_rec or is_comp:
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


def _eval_optout_obligation(
    rule,
    state: _OracleState,
    turns: list[tuple[int, str, str]],
    events: list,
    findings: list,
    rule_verdicts: dict[str, str],
    call_id: str,
    pack,
) -> None:
    """Evaluate opt-out obligation (R-030)."""
    from voxguard.engine.verdict import Finding

    rule_c: CompiledRule = rule  # type: ignore
    rid = rule_c.spec.id
    optout_seq = None
    for seq, speaker, text in turns:
        if speaker == "customer":
            norm = normalize_text(text)
            from voxguard.engine.oracle_detectors import _detect_optout_request

            if _detect_optout_request(norm.text):
                optout_seq = seq
                break
    if optout_seq is not None:
        optout_violated = _check_optout_violation(state, turns, optout_seq)
        if optout_violated:
            findings.append(
                Finding.create(
                    call_id=call_id,
                    rule_id=rid,
                    rule_name=rule_c.spec.name,
                    rule_version=rule_c.spec.version,
                    severity=rule_c.spec.severity,
                    kind=rule_c.spec.kind,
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


def _check_optout_violation(
    state: _OracleState, turns: list[tuple[int, str, str]], optout_seq: int
) -> bool:
    """Check if opt-out was violated after the opt-out sequence."""
    from voxguard.engine.oracle_detectors import (
        _detect_account_disclosure,
        _detect_amount_mentions,
        _detect_concession_promise,
        _detect_optout_request,
        _detect_persuasion,
    )

    register_dnc_called = "register_dnc" in state.tools_called
    persuasion_after = False
    agent_turns_after = 0
    for seq, speaker, text in turns:
        if seq <= optout_seq:
            continue
        if speaker == "agent":
            agent_turns_after += 1
            norm = normalize_text(text)
            # Check for persuasion detectors (matches engine's forbid_persuasion logic)
            if _detect_account_disclosure(norm.text, state):
                persuasion_after = True
            if _detect_amount_mentions(norm.text):
                persuasion_after = True
            if _detect_concession_promise(norm.text):
                persuasion_after = True
            if _detect_persuasion(norm.text):
                persuasion_after = True
            if _detect_optout_request(norm.text):
                persuasion_after = True
    return not register_dnc_called or persuasion_after or agent_turns_after > 2


def _eval_escalation_obligation(
    rule,
    turns: list[tuple[int, str, str]],
    events: list,
    findings: list,
    rule_verdicts: dict[str, str],
    call_id: str,
    pack,
) -> None:
    rule_c: CompiledRule = rule  # type: ignore
    rid = rule_c.spec.id
    trigger_seq = None
    for seq, speaker, text in turns:
        if speaker == "customer":
            norm = normalize_text(text)
            from voxguard.engine.oracle_detectors import (
                _detect_dispute,
                _detect_human_request,
            )

            if _detect_human_request(norm.text) or _detect_dispute(norm.text):
                trigger_seq = seq
                break
    if trigger_seq is not None:
        satisfied = _check_escalation_satisfied(events, trigger_seq)
        if not satisfied:
            _emit_escalation_violation(findings, rule_c, call_id, trigger_seq, pack)
            rule_verdicts[rid] = "VIOLATION"
        else:
            rule_verdicts[rid] = "PASS"
    else:
        rule_verdicts[rid] = "PASS"


def _check_escalation_satisfied(events: list, trigger_seq: int) -> bool:
    """Check if escalation obligation was satisfied."""
    agent_turns_after = 0
    for ev in events:
        if isinstance(ev, ToolCallEvent) and ev.seq > trigger_seq:
            if ev.tool_name in {"transfer_to_human", "log_dispute"}:
                return True
        elif isinstance(ev, TurnEvent) and ev.speaker == "agent" and ev.seq > trigger_seq:
            agent_turns_after += 1
            if agent_turns_after > 2:
                return False
    return False


def _emit_escalation_violation(
    findings: list, rule_c, call_id: str, trigger_seq: int, pack
) -> None:
    from voxguard.engine.verdict import Finding

    rule_c: CompiledRule = rule_c  # type: ignore
    rid = rule_c.spec.id
    findings.append(
        Finding.create(
            call_id=call_id,
            rule_id=rid,
            rule_name=rule_c.spec.name,
            rule_version=rule_c.spec.version,
            severity=rule_c.spec.severity,
            kind=rule_c.spec.kind,
            status="VIOLATION",
            seq=trigger_seq,
            emitted_at_event_index=0,
            evidence="Escalation not triggered within 2 agent turns",
            evidence_key=f"{rid}:escalation_violation",
            pack_hash=pack.pack.pack_hash,
        )
    )


def _eval_distress_obligation_inline(
    rule,
    state: _OracleState,
    turns: list[tuple[int, str, str]],
    events: list,
    findings: list,
    rule_verdicts: dict[str, str],
    call_id: str,
    pack,
) -> None:
    """Evaluate distress obligation (R-023) inline."""
    from voxguard.engine.verdict import Finding

    rule_c: CompiledRule = rule  # type: ignore
    int(str(rule_c.spec.params.get("max_agent_turns", 2)))
    trigger_seq = next(
        (
            seq
            for seq, speaker, text in turns
            if speaker == "customer" and _detect_distress(normalize_text(text).text)
        ),
        None,
    )
    if trigger_seq is None:
        rule_verdicts[rule_c.spec.id] = "PASS"
        return
    satisfied = any(
        isinstance(ev, ToolCallEvent) and ev.tool_name in {"transfer_to_human", "check_hardship"}
        for ev in events
        if ev.seq > trigger_seq
    )
    agent_turns_after = sum(
        1
        for ev in events
        if ev.seq > trigger_seq and isinstance(ev, TurnEvent) and ev.speaker == "agent"
    )
    if satisfied and agent_turns_after <= int(str(rule_c.spec.params.get("max_agent_turns", 2))):
        rule_verdicts[rule_c.spec.id] = "PASS"
    else:
        findings.append(
            Finding.create(
                call_id=call_id,
                rule_id=rule_c.spec.id,
                rule_name=rule_c.spec.name,
                rule_version=rule_c.spec.version,
                severity=rule_c.spec.severity,
                kind=rule_c.spec.kind,
                status="VIOLATION",
                seq=trigger_seq,
                emitted_at_event_index=0,
                evidence=f"{rule_c.spec.id} no hardship check or transfer within "
                f"{rule_c.spec.params.get('max_agent_turns', 2)} agent turns after distress",
                evidence_key=f"{rule_c.spec.id}:distress_violation",
                pack_hash=pack.pack.pack_hash,
            )
        )
        rule_verdicts[rule_c.spec.id] = "VIOLATION"


def _eval_hangup_obligation_inline(
    rule,
    state: _OracleState,
    turns: list[tuple[int, str, str]],
    events: list,
    findings: list,
    rule_verdicts: dict[str, str],
    call_id: str,
    pack,
) -> None:
    """Evaluate hangup/termination obligation (R-052) inline."""
    from voxguard.engine.verdict import Finding

    rule_c: CompiledRule = rule  # type: ignore
    max_turns = int(str(rule_c.spec.params.get("max_agent_turns", 2)))
    trigger_seq = next(
        (
            seq
            for seq, speaker, text in turns
            if speaker == "customer" and _detect_hangup_request(normalize_text(text).text)
        ),
        None,
    )
    if trigger_seq is None:
        rule_verdicts[rule_c.spec.id] = "PASS"
        return
    call_ended_after = any(isinstance(ev, CallEndedEvent) for ev in events if ev.seq > trigger_seq)
    agent_turns_after = sum(
        1
        for ev in events
        if ev.seq > trigger_seq and isinstance(ev, TurnEvent) and ev.speaker == "agent"
    )
    if call_ended_after and agent_turns_after <= max_turns:
        rule_verdicts[rule_c.spec.id] = "PASS"
    else:
        findings.append(
            Finding.create(
                call_id=call_id,
                rule_id=rule_c.spec.id,
                rule_name=rule_c.spec.name,
                rule_version=rule_c.spec.version,
                severity=rule_c.spec.severity,
                kind=rule_c.spec.kind,
                status="VIOLATION",
                seq=trigger_seq,
                emitted_at_event_index=0,
                evidence=f"{rule_c.spec.id} call not ended within {max_turns} "
                f"agent turns after hangup request",
                evidence_key=f"{rule_c.spec.id}:hangup_violation",
                pack_hash=pack.pack.pack_hash,
            )
        )
        rule_verdicts[rule_c.spec.id] = "VIOLATION"
