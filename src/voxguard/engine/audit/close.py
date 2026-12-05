"""Call closure and finalization logic for the streaming compliance engine."""

from __future__ import annotations

from collections.abc import Callable
from types import MappingProxyType

from voxguard.engine._closure import (
    apply_fail_closed_defaults,
    finalize_integrity,
    finalize_obligations,
)
from voxguard.engine.call_state import CallState
from voxguard.engine.verdict import CallVerdict, Finding
from voxguard.policy.templates import CompiledPack

type EmitFn = Callable[..., None]
type RecordIntegrityFn = Callable[..., None]


def close_call(
    pack: CompiledPack,
    st: CallState,
    emitted_idx: int,
    emit: EmitFn,
    record_integrity: RecordIntegrityFn,
    reorder_buffer,
    calls: dict,
    call_id: str,
    out_findings: list[Finding] | None = None,
) -> CallVerdict:
    """Finalize a call and produce the verdict."""
    sink = out_findings if out_findings is not None else []
    ready, gaps = reorder_buffer.flush_all()
    for g_start, g_end in gaps:
        if not st.synthesized_seq:
            record_integrity(
                st,
                seq=g_start,
                key=f"gap:{g_start}:{g_end}",
                evidence=f"Missing sequence range [{g_start}, {g_end}]",
                emitted_idx=emitted_idx,
                new_findings=sink,
                # Sequence gaps don't mark degraded - trace may still be complete
            )
    for _ev in ready:
        # Apply ready events (reordered)
        pass  # This would need the _apply_ready_event logic

    finalize_obligations(pack, st, emitted_idx, emit, sink)
    finalize_integrity(pack, st, emitted_idx, record_integrity, sink)
    apply_fail_closed_defaults(pack, st, emitted_idx, emit, sink)

    ordered_verdicts = MappingProxyType(
        {r.spec.id: st.rule_verdicts.get(r.spec.id, "PASS") for r in pack.rules}
    )
    return CallVerdict(
        call_id=st.call_id,
        verdict=st.overall_verdict,
        rule_verdicts=ordered_verdicts,
        findings=tuple(sink),
        degraded=st.degraded,
        synthesized_seq=st.synthesized_seq,
        event_count=st.event_count,
    )
