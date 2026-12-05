"""Call started event handling for the streaming compliance engine."""

from __future__ import annotations

from collections.abc import Callable

from voxguard.engine.call_state import CallState
from voxguard.engine.verdict import Finding
from voxguard.policy.templates import CompiledPack, CompiledRule
from voxguard.schema.events import CallStartedEvent
from voxguard.timeutil import is_within_calling_hours

type EmitFn = Callable[..., None]


def handle_call_started(
    st: CallState,
    ev: CallStartedEvent,
    emitted_idx: int,
    new_findings: list[Finding],
    pack: CompiledPack,
    rules_by_id: dict[str, CompiledRule],
    emit: EmitFn,
    clock_mono: float,
) -> None:
    """Process call_started event and initialize call state."""
    st.call_started_seen = True
    from voxguard.schema.context import CallContext

    st.context = CallContext(
        call_id=ev.call_id,
        customer_id=ev.customer_id,
        loan_id=ev.loan_id,
        campaign=ev.campaign,
        agent_version=ev.agent_version,
        customer_tz=ev.customer_tz,
        preferred_language=ev.preferred_language,
        crm=ev.crm,
        flags=ev.flags,
        synthesized_seq=ev.synthesized_seq,
    )
    st.person_confirmed_flag = ev.flags.person_confirmed
    st.allowed_amount_set.update(ev.crm.allowed_amounts())
    st.synthesized_seq = st.synthesized_seq or ev.synthesized_seq
    r024 = rules_by_id.get("R-024")
    try:
        in_hours = is_within_calling_hours(ev.ts, ev.customer_tz, pack.start_hour, pack.end_hour)
        st.within_calling_hours = in_hours
        if not in_hours and r024 is not None:
            emit(
                st,
                r024,
                "VIOLATION",
                seq=ev.seq,
                evidence=f"call_started at {ev.ts_raw} outside hours ({ev.customer_tz})",
                evidence_key=f"R-024:{ev.seq}",
                emitted_idx=0,
                new_findings=new_findings,
            )
    except ValueError as exc:
        st.within_calling_hours = None
        st.degraded = True
        if r024 is not None:
            emit(
                st,
                r024,
                "INDETERMINATE",
                seq=ev.seq,
                evidence=str(exc),
                evidence_key=f"R-024:tz:{ev.seq}",
                emitted_idx=0,
                new_findings=new_findings,
            )
