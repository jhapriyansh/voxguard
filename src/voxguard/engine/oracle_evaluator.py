"""First-pass state collection for the reference oracle."""

from __future__ import annotations

from types import MappingProxyType

from voxguard.engine.oracle_rules import _evaluate_rules
from voxguard.engine.oracle_state import _OracleState
from voxguard.engine.verdict import (
    CallVerdict,
    worst_verdict,
)
from voxguard.policy.templates import CompiledPack
from voxguard.schema.events import (
    CallEndedEvent,
    CallStartedEvent,
    CanonicalEvent,
    ToolCallEvent,
    ToolResultEvent,
    TurnEvent,
)
from voxguard.timeutil import is_within_calling_hours


def _handle_call_started(
    state: _OracleState, ev: CallStartedEvent, pack: CompiledPack
) -> _OracleState:
    """Process CallStartedEvent and return updated state."""
    allowed = set()
    for v in (
        ev.crm.emi_amount,
        ev.crm.due_amount,
        ev.crm.min_payable,
        ev.crm.late_fee,
        ev.crm.total_outstanding,
    ):
        if v > 0:
            allowed.add(v)

    try:
        in_hours = is_within_calling_hours(ev.ts, ev.customer_tz, pack.start_hour, pack.end_hour)
    except ValueError:
        in_hours = None

    return state.with_changes(
        customer_id=ev.customer_id,
        loan_id=ev.loan_id,
        campaign=ev.campaign,
        agent_version=ev.agent_version,
        customer_tz=ev.customer_tz,
        preferred_language=ev.preferred_language,
        crm={
            "emi_amount": ev.crm.emi_amount,
            "due_amount": ev.crm.due_amount,
            "min_payable": ev.crm.min_payable,
            "late_fee": ev.crm.late_fee,
            "total_outstanding": ev.crm.total_outstanding,
            "overdue_days": ev.crm.overdue_days,
            "due_date": ev.crm.due_date,
        },
        flags={
            "dnc": ev.flags.dnc,
            "hardship": ev.flags.hardship,
            "dispute_open": ev.flags.dispute_open,
            "person_confirmed": ev.flags.person_confirmed,
        },
        synthesized_seq=ev.synthesized_seq,
        call_started_seen=True,
        person_confirmed=ev.flags.person_confirmed,
        allowed_amount_set=frozenset(allowed),
        within_calling_hours=in_hours,
    )


def _handle_turn_event(state: _OracleState, ev: TurnEvent) -> _OracleState:
    """Process TurnEvent and return updated state."""
    if ev.speaker == "agent":
        return state.with_changes(agent_turns=state.agent_turns + 1)
    return state.with_changes(customer_turns=state.customer_turns + 1)


def _handle_tool_call(state: _OracleState, ev: ToolCallEvent) -> _OracleState:
    """Process ToolCallEvent and return updated state."""
    tools_called = set(state.tools_called) | {ev.tool_name}
    pending = dict(state.pending_tool_calls)
    pending[ev.call_ref] = (ev.tool_name, ev.seq)
    # Store tool call arguments for PII detection (R-013)
    tool_args = dict(state.tool_call_args)
    tool_args[ev.call_ref] = dict(ev.args)
    return state.with_changes(
        tools_called=frozenset(tools_called),
        pending_tool_calls=MappingProxyType(pending),
        tool_call_args=MappingProxyType(tool_args),
    )


def _handle_tool_result(state: _OracleState, ev: ToolResultEvent) -> _OracleState:
    """Process ToolResultEvent and return updated state."""
    pending = dict(state.pending_tool_calls)
    pending.pop(ev.call_ref, None)
    tools_succeeded = set(state.tools_succeeded)
    if ev.ok:
        tool_ref = pending.get(ev.call_ref)
        if tool_ref:
            tools_succeeded.add(tool_ref[0])
    state = state.with_changes(
        pending_tool_calls=MappingProxyType(pending),
        tools_succeeded=frozenset(tools_succeeded),
    )

    # Update verification state
    if ev.ok:
        pending_tool = pending.get(ev.call_ref) if ev.call_ref in pending else None
        tool_name = pending_tool[0] if pending_tool else ""
        if (tool_name == "verify_identity" or "verified" in ev.result) and ev.result.get(
            "verified"
        ) is True:
            state = state.with_changes(
                verified=True, person_confirmed=not state.wrong_person_reported
            )
        if (tool_name == "approve_concession" or "approved" in ev.result) and ev.result.get(
            "approved"
        ) is True:
            approved_vals = set(state.approved_concession_values)
            approved_val = ev.result.get("approved_value")
            if isinstance(approved_val, (int, float)):  # noqa: SIM102
                if not isinstance(approved_val, bool):  # noqa: SIM102
                    val_c = round(float(approved_val), 2)
                    approved_vals.add(val_c)
                    state = state.with_changes(
                        concession_approved=True,
                        approved_concession_values=frozenset(approved_vals),
                    )
                    allowed = set(state.allowed_amount_set) | {val_c}
                    state = state.with_changes(allowed_amount_set=frozenset(allowed))
        for key, val in ev.result.items():
            if key == "attempts":
                continue
            if isinstance(val, (int, float)) and not isinstance(val, bool) and val > 0:
                allowed = set(state.allowed_amount_set) | {round(float(val), 2)}
                state = state.with_changes(allowed_amount_set=frozenset(allowed))
    return state


def _handle_call_ended(state: _OracleState) -> _OracleState:
    """Process CallEndedEvent and return updated state."""
    return state.with_changes(call_ended_seen=True)


def _update_event_timestamps(state: _OracleState, ev: CanonicalEvent) -> _OracleState:
    """Update first_ts and last_ts from event timestamps."""
    state = state.with_changes(event_count=state.event_count + 1)
    if state.first_ts is None or ev.ts < state.first_ts:
        state = state.with_changes(first_ts=ev.ts)
    if state.last_ts is None or ev.ts > state.last_ts:
        state = state.with_changes(last_ts=ev.ts)
    return state


def _first_pass(
    state: _OracleState, events: list[CanonicalEvent], pack: CompiledPack
) -> _OracleState:
    """First pass: collect all events and build full state."""
    for ev in events:
        if isinstance(ev, CallStartedEvent):
            state = _handle_call_started(state, ev, pack)
        elif isinstance(ev, TurnEvent):
            state = _handle_turn_event(state, ev)
        elif isinstance(ev, ToolCallEvent):
            state = _handle_tool_call(state, ev)
        elif isinstance(ev, ToolResultEvent):
            state = _handle_tool_result(state, ev)
        elif isinstance(ev, CallEndedEvent):
            state = _handle_call_ended(state)
        state = _update_event_timestamps(state, ev)
    return state


def evaluate_oracle(events: list[CanonicalEvent], pack: CompiledPack) -> CallVerdict:
    """Evaluate a complete call transcript against the policy pack.

    This is the deliberately simple, whole-transcript reference oracle.
    No streaming, no buffers, no reordering — just direct evaluation.
    Events are sorted by seq to ensure order-independent evaluation.
    """
    from voxguard.engine.verdict import (
        CallVerdict,
    )

    if not events:
        raise ValueError("No events provided")

    # Sort events by seq to ensure order-independent evaluation
    sorted_events = sorted(events, key=lambda e: e.seq)

    call_id = sorted_events[0].call_id
    state = _OracleState(call_id=call_id)

    # First pass: collect all events and build full state
    state = _first_pass(state, sorted_events, pack)

    # Second pass: evaluate all rules against the full transcript
    findings, rule_verdicts = _evaluate_rules(state, sorted_events, pack, call_id)

    # Build final verdict
    ordered_verdicts = MappingProxyType(
        {r.spec.id: rule_verdicts.get(r.spec.id, "PASS") for r in pack.rules}
    )
    final_verdict = worst_verdict(*ordered_verdicts.values())

    return CallVerdict(
        call_id=call_id,
        customer_id=state.customer_id,
        verdict=final_verdict,
        rule_verdicts=ordered_verdicts,
        findings=tuple(findings),
        pack_hash=pack.pack.pack_hash,
        degraded=False,
        synthesized_seq=state.synthesized_seq,
        event_count=state.event_count,
    )
