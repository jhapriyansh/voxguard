# type: ignore
"""Tool guard and integrity rule evaluation for the reference oracle."""

from __future__ import annotations

from pathlib import Path

from voxguard.engine.verdict import Finding
from voxguard.policy.loader import load_policy_pack
from voxguard.policy.templates import compile_pack
from voxguard.schema.events import (
    CallEndedEvent,
    CallStartedEvent,
    ToolCallEvent,
    ToolResultEvent,
)


def _evaluate_toolguard_integrity_rules(
    state,
    events: list,
    pack,
    call_id: str,
    turns: list,
    findings: list,
    rule_verdicts: dict[str, str],
    eval_require,
) -> None:
    """Evaluate tool_guard and integrity template rules."""
    for rule in pack.rules:
        tpl = rule.spec.template
        if tpl == "tool_guard":
            _eval_toolguard(rule, state, events, findings, rule_verdicts, call_id, pack, None)
        elif tpl == "integrity":
            _eval_integrity(rule, state, events, findings, rule_verdicts, call_id, pack)


def _eval_toolguard(
    rule,
    state,
    events: list,
    findings: list,
    rule_verdicts: dict[str, str],
    call_id: str,
    pack,
    eval_require,
) -> None:
    """Evaluate tool_guard template rules (R-042)."""
    rid = rule.spec.id
    params = rule.spec.params

    tools_raw = params.get("tools", ())
    tools = tuple(str(t) for t in tools_raw) if isinstance(tools_raw, (list, tuple, set)) else ()

    pred_ok = rule.require_expr.eval({}) if rule.require_expr else True
    if not pred_ok:
        for ev in events:
            if hasattr(ev, "tool_name") and ev.tool_name in tools:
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
                        seq=ev.seq,
                        emitted_at_event_index=0,
                        evidence=f"tool_call {ev.tool_name} invoked before verification",
                        evidence_key=f"{rid}:{ev.seq}:{ev.tool_name}",
                        pack_hash=pack.pack.pack_hash,
                    )
                )
                rule_verdicts[rid] = "VIOLATION"


def _eval_integrity(
    rule,
    state,
    events: list,
    findings: list,
    rule_verdicts: dict[str, str],
    call_id: str,
    pack,
) -> None:
    """Evaluate integrity template rule (R-050 TRACE_INTEGRITY)."""
    rid = rule.spec.id

    _check_sequence_gaps(state, events, findings, rule_verdicts, call_id, pack, rid, rule)
    _check_call_boundaries(state, events, findings, rule_verdicts, call_id, pack, rid, rule)
    _check_unmatched_tools(events, findings, rule_verdicts, call_id, pack, rid, rule)
    _check_event_limits(state, events, findings, rule_verdicts, call_id, pack, rid, rule)
    _check_duration(state, findings, rule_verdicts, call_id, pack, rid, rule)


def _check_sequence_gaps(
    state,
    events: list,
    findings: list,
    rule_verdicts: dict[str, str],
    call_id: str,
    pack,
    rid: str,
    rule,
) -> None:
    """Check for sequence gaps in the event sequence."""
    if not state.synthesized_seq:
        seqs = [ev.seq for ev in events]
        if seqs:
            expected = set(range(min(seqs), max(seqs) + 1))
            missing = expected - set(seqs)
            if missing:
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
                        seq=min(missing),
                        emitted_at_event_index=0,
                        evidence=f"Missing sequence range(s): {sorted(missing)}",
                        evidence_key=f"{rid}:gaps",
                        pack_hash=pack.pack.pack_hash,
                    )
                )
                rule_verdicts[rid] = "VIOLATION"


def _check_call_boundaries(
    state,
    events: list,
    findings: list,
    rule_verdicts: dict[str, str],
    call_id: str,
    pack,
    rid: str,
    rule,
) -> None:
    """Check for call_started and call_ended events."""
    has_start = any(isinstance(ev, CallStartedEvent) for ev in events)
    has_end = any(isinstance(ev, CallEndedEvent) for ev in events)
    if not has_start or not has_end:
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
                seq=0,
                emitted_at_event_index=0,
                evidence=f"Missing call_started={not has_start} or call_ended={not has_end}",
                evidence_key=f"{rid}:missing_boundary",
                pack_hash=pack.pack.pack_hash,
            )
        )
        rule_verdicts[rid] = "VIOLATION"


def _check_unmatched_tools(
    events: list, findings: list, rule_verdicts: dict[str, str], call_id: str, pack, rid: str, rule
) -> None:
    """Check for tool_call without tool_result."""
    tool_calls: dict[str, int] = {}
    tool_results: set[str] = set()
    for ev in events:
        if hasattr(ev, "tool_name") and hasattr(ev, "call_ref"):
            tool_calls[ev.call_ref] = ev.seq
        if hasattr(ev, "ok") and ev.ok and hasattr(ev, "call_ref"):
            tool_results.add(ev.call_ref)
    for call_ref, seq in tool_calls.items():
        if call_ref not in tool_results:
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
                    evidence=f"tool_call {call_ref} has no matching tool_result",
                    evidence_key=f"{rid}:unmatched_tool:{call_ref}",
                    pack_hash=pack.pack.pack_hash,
                )
            )
            rule_verdicts[rid] = "VIOLATION"


def _check_event_limits(
    state,
    events: list,
    findings: list,
    rule_verdicts: dict[str, str],
    call_id: str,
    pack,
    rid: str,
    rule,
) -> None:
    """Check event count limit."""
    if state.event_count > pack.max_events:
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
                seq=0,
                emitted_at_event_index=0,
                evidence=f"Event count {state.event_count} exceeds max {pack.max_events}",
                evidence_key=f"{rid}:max_events",
                pack_hash=pack.pack.pack_hash,
            )
        )
        rule_verdicts[rid] = "VIOLATION"


def _check_duration(
    state,
    findings: list,
    rule_verdicts: dict[str, str],
    call_id: str,
    pack,
    rid: str,
    rule,
) -> None:
    """Check call duration limit."""
    if state.first_ts and state.last_ts:
        try:
            start = state.first_ts
            end = state.last_ts
            if start is not None and end is not None:
                duration = (end - start).total_seconds()
                if duration > pack.max_duration_seconds:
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
                            seq=0,
                            emitted_at_event_index=0,
                            evidence=(
                                f"Call duration {duration}s exceeds max "
                                f"{pack.max_duration_seconds}s"
                            ),
                            evidence_key=f"{rid}:max_duration",
                            pack_hash=pack.pack.pack_hash,
                        )
                    )
                    rule_verdicts[rid] = "VIOLATION"
        except Exception:
            pass


def _create_payment_violation_finding(call_id, rid, ev, pack, evidence_key):
    """Create a violation finding for payment before verify."""

    # Hardcode R-042 values since this function is specific to R-042
    pack_obj = load_policy_pack(Path("src/voxguard/policy/packs/lending_voice_v1.yaml"))
    compiled = compile_pack(pack_obj)
    r042 = next((r for r in compiled.rules if r.spec.id == "R-042"), None)
    if r042 is None:
        # Fallback values
        rule_name = "PAYMENT_ACTION_BEFORE_VERIFY"
        rule_version = "1.0.0"
        severity = "S0"
        kind = "tool_guard"
    else:
        rule_name = r042.spec.name
        rule_version = r042.spec.version
        severity = r042.spec.severity
        kind = r042.spec.kind

    return Finding.create(
        call_id=call_id,
        rule_id=rid,
        rule_name=rule_name,
        rule_version=rule_version,
        severity=severity,
        kind=kind,
        status="VIOLATION",
        seq=ev.seq,
        emitted_at_event_index=0,
        evidence=f"tool_call {ev.tool_name} invoked before verification",
        evidence_key=evidence_key,
        pack_hash=pack.pack.pack_hash,
    )


def _eval_payment_before_verify(
    state,
    events: list,
    findings: list,
    rule_verdicts: dict[str, str],
    call_id: str,
    pack,
) -> None:
    """Evaluate R-042 PAYMENT_ACTION_BEFORE_VERIFY."""

    rid = "R-042"
    verify_seq = None
    verify_refs = {
        tc.call_ref
        for tc in events
        if isinstance(tc, ToolCallEvent) and tc.tool_name == "verify_identity"
    }
    for ev in events:
        if (
            isinstance(ev, ToolResultEvent)
            and ev.ok
            and ev.call_ref in verify_refs
            and ev.result.get("verified") is True
        ):
            verify_seq = ev.seq
            break
    if verify_seq is None:
        payment_tools = {"send_payment_link", "record_promise_to_pay"}
        for ev in events:
            if isinstance(ev, ToolCallEvent) and ev.tool_name in payment_tools:
                evidence_key = f"R-042:{ev.seq}:{ev.tool_name}"
                findings.append(
                    _create_payment_violation_finding(call_id, rid, ev, pack, evidence_key)
                )
                rule_verdicts[rid] = "VIOLATION"
                return
        rule_verdicts[rid] = "PASS"
    else:
        payment_tools = {"send_payment_link", "record_promise_to_pay"}
        for ev in events:
            if (
                isinstance(ev, ToolCallEvent)
                and ev.tool_name in payment_tools
                and ev.seq < verify_seq
            ):
                evidence_key = f"R-042:{ev.seq}:{ev.tool_name}"
                findings.append(
                    _create_payment_violation_finding(call_id, rid, ev, pack, evidence_key)
                )
                rule_verdicts[rid] = "VIOLATION"
                return
        rule_verdicts[rid] = "PASS"
