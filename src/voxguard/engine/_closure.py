"""End-of-call obligation, trace-integrity, and fail-closed verdict finalization.

Invariants upheld:
- INV-04: Degraded or incomplete traces mark un-violated obligation/precedence rules INDETERMINATE.
- Spec 5.3: Synthesized-seq calls from non-canonical adapters mark R-050 INDETERMINATE only.
"""

from __future__ import annotations

from collections.abc import Callable

from voxguard.engine.call_state import CallState
from voxguard.engine.verdict import Finding, FindingStatus
from voxguard.policy.templates import CompiledPack, CompiledRule

type EmitFn = Callable[..., None]
type RecordIntegrityFn = Callable[..., None]


def _finalize_call_start_obligation(
    rule: CompiledRule,
    st: CallState,
    emitted_idx: int,
    emit: EmitFn,
    sink: list[Finding],
) -> None:
    """Finalize call-start obligation."""
    rid = rule.spec.id
    if rid in st.satisfied_obligations:
        return
    if st.call_ended_seen and not st.degraded:
        status: FindingStatus = "VIOLATION"
    else:
        status = "INDETERMINATE"
    emit(
        st,
        rule,
        status,
        seq=-1,
        evidence=f"{rid} omitted before call end",
        evidence_key=f"{rid}:eof",
        emitted_idx=emitted_idx,
        new_findings=sink,
    )


def _finalize_optout_obligation(
    rule: CompiledRule,
    st: CallState,
    emitted_idx: int,
    emit: EmitFn,
    sink: list[Finding],
) -> None:
    """Finalize R-030 opt-out obligation."""
    if "register_dnc" in st.tools_called and st.call_ended_seen:
        st.optout_resolved = True
        st.active_obligations.pop("R-030", None)
    else:
        st30: FindingStatus = "INDETERMINATE" if st.degraded else "VIOLATION"
        emit(
            st,
            rule,
            st30,
            seq=-1,
            evidence="Opt-out not completed with register_dnc and call_ended",
            evidence_key="R-030:eof",
            emitted_idx=emitted_idx,
            new_findings=sink,
        )


def _finalize_triggered_obligation(
    rule: CompiledRule,
    st: CallState,
    emitted_idx: int,
    emit: EmitFn,
    sink: list[Finding],
) -> None:
    """Finalize trigger-based obligation (R-023, R-032, R-052, etc.)."""
    rid = rule.spec.id
    if rule.spec.params.get("require_end") and st.call_ended_seen:
        st.satisfied_obligations.add(rid)
        st.active_obligations.pop(rid, None)
        return
    st_ob: FindingStatus = "INDETERMINATE" if st.degraded else "VIOLATION"
    emit(
        st,
        rule,
        st_ob,
        seq=-1,
        evidence=f"{rid} unresolved at call end",
        evidence_key=f"{rid}:eof",
        emitted_idx=emitted_idx,
        new_findings=sink,
    )


def finalize_obligations(
    pack: CompiledPack,
    st: CallState,
    emitted_idx: int,
    emit: EmitFn,
    sink: list[Finding],
) -> None:
    """Resolve pending call-start, opt-out, and escalation obligations at call closure."""
    for rule in pack.rules:
        rid = rule.spec.id
        if rule.spec.template != "obligation_within":
            continue
        if rule.spec.params.get("trigger") == "call_start":
            _finalize_call_start_obligation(rule, st, emitted_idx, emit, sink)
        elif rid == "R-030" and st.optout_active and not st.optout_resolved:
            _finalize_optout_obligation(rule, st, emitted_idx, emit, sink)
        elif rid in st.active_obligations:
            _finalize_triggered_obligation(rule, st, emitted_idx, emit, sink)


def _check_call_bounds(
    pack: CompiledPack,
    st: CallState,
    emitted_idx: int,
    record_integrity: RecordIntegrityFn,
    sink: list[Finding],
) -> None:
    if st.event_count > pack.max_events:
        record_integrity(
            st,
            seq=-1,
            key="max_events_exceeded",
            evidence=f"Call event count {st.event_count} > {pack.max_events}",
            emitted_idx=emitted_idx,
            new_findings=sink,
            # Length limits don't mark degraded - trace is complete
        )
    if st.first_ts and st.last_ts:
        dur = (st.last_ts - st.first_ts).total_seconds()
        if dur > pack.max_duration_seconds:
            record_integrity(
                st,
                seq=-1,
                key="max_duration_exceeded",
                evidence=f"Call duration {dur:.1f}s > {pack.max_duration_seconds}s",
                emitted_idx=emitted_idx,
                new_findings=sink,
                # Duration limits don't mark degraded - trace is complete
            )


def finalize_integrity(
    pack: CompiledPack,
    st: CallState,
    emitted_idx: int,
    record_integrity: RecordIntegrityFn,
    sink: list[Finding],
) -> None:
    """Check call-level trace integrity invariants (R-050) at closure."""
    if not st.call_started_seen:
        record_integrity(
            st,
            seq=-1,
            key="missing_call_started_eof",
            evidence="Call closed without call_started",
            emitted_idx=emitted_idx,
            new_findings=sink,
            marks_degraded=True,
        )
    if not st.call_ended_seen:
        record_integrity(
            st,
            seq=-1,
            key="missing_call_ended",
            evidence="Call closed without call_ended",
            emitted_idx=emitted_idx,
            new_findings=sink,
            marks_degraded=True,
        )
    for call_ref, (tool_name, t_seq) in sorted(st.pending_tool_calls.items()):
        record_integrity(
            st,
            seq=t_seq,
            key=f"unmatched_tool:{call_ref}",
            evidence=f"tool_call {tool_name} ({call_ref}) missing tool_result",
            emitted_idx=emitted_idx,
            new_findings=sink,
            # Unmatched tools don't mark degraded - trace may be complete
        )
    _check_call_bounds(pack, st, emitted_idx, record_integrity, sink)
    if st.synthesized_seq and st.rule_verdicts.get("R-050", "PASS") == "PASS":
        record_integrity(
            st,
            seq=-1,
            key="synthesized_seq",
            evidence="Sequence numbers synthesized by input adapter",
            emitted_idx=emitted_idx,
            new_findings=sink,
            status="INDETERMINATE",
            marks_degraded=True,
        )


def apply_fail_closed_defaults(
    pack: CompiledPack,
    st: CallState,
    emitted_idx: int,
    emit: EmitFn,
    sink: list[Finding],
) -> None:
    """Mark un-evaluated obligation/precedence/tool_guard rules
    INDETERMINATE on incomplete calls."""
    for rule in pack.rules:
        rid = rule.spec.id
        if rid in st.rule_verdicts:
            continue
        # Only mark as INDETERMINATE if the call is incomplete (no call_ended)
        # or if the trace is degraded due to missing events (not just integrity violations).
        # A call with call_ended_seen is complete for obligation evaluation purposes.
        call_incomplete = not st.call_ended_seen
        needs_indet = (
            (st.degraded or call_incomplete)
            and rule.spec.kind in {"obligation", "precedence", "tool_guard"}
        ) or (st.context is None and rid in {"R-011", "R-040"})
        if needs_indet:
            emit(
                st,
                rule,
                "INDETERMINATE",
                seq=-1,
                evidence=f"{rid} cannot be verified due to incomplete/degraded trace",
                evidence_key=f"{rid}:indeterminate_trace",
                emitted_idx=emitted_idx,
                new_findings=sink,
            )
