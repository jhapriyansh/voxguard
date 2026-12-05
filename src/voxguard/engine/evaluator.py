"""Streaming per-call policy evaluator with reorder buffer, S0 emission, and TTL closure.

Invariants upheld:
- INV-01/02/03/04: Deterministic, order-independent within window, idempotent, fail-closed.
- INV-09: Call state is evicted upon closure or inactivity TTL.
- INV-10/11/12: Pack hash in every finding, evidence redacted, S0 emitted on violating event.
"""

from __future__ import annotations

from types import MappingProxyType

from voxguard.detectors import DetectorRegistry, build_default_registry
from voxguard.engine._closure import (
    apply_fail_closed_defaults,
    finalize_integrity,
    finalize_obligations,
)
from voxguard.engine._rules import (
    apply_tool_result,
    evaluate_agent_turn,
    evaluate_tool_call,
)
from voxguard.engine.call_state import CallState
from voxguard.engine.engine_config import EngineConfig
from voxguard.engine.rules.customer import evaluate_customer_rules, evaluate_customer_turn
from voxguard.engine.verdict import (
    VERDICT_RANK,
    CallVerdict,
    Finding,
    FindingStatus,
    worst_verdict,
)
from voxguard.policy.templates import CompiledPack, CompiledRule
from voxguard.schema.context import CallContext
from voxguard.schema.events import (
    CallEndedEvent,
    CallStartedEvent,
    CanonicalEvent,
    ToolCallEvent,
    ToolResultEvent,
    TransferEvent,
    TurnEvent,
)
from voxguard.text.normalize import normalize_text
from voxguard.timeutil import Clock, SystemClock, is_within_calling_hours


class StreamingAuditor:
    """Stateful streaming compliance auditor managing active calls and TTL eviction."""

    def __init__(
        self,
        compiled_pack: CompiledPack,
        *,
        registry: DetectorRegistry | None = None,
        clock: Clock | None = None,
        config: EngineConfig | None = None,
    ) -> None:
        self._pack = compiled_pack
        self._registry = registry or build_default_registry()
        self._clock = clock or SystemClock()
        self._cfg = config or EngineConfig()
        self._calls: dict[str, CallState] = {}
        self._rules_by_id: dict[str, CompiledRule] = {r.spec.id: r for r in compiled_pack.rules}
        self._ingested_count = 0

    @property
    def active_call_count(self) -> int:
        """Number of calls currently retained in memory."""
        return len(self._calls)

    @property
    def pack_hash(self) -> str:
        """Canonical SHA-256 hash of the active policy pack."""
        return self._pack.pack.pack_hash

    def _get_or_create_state(self, call_id: str, now_mono: float) -> CallState:
        st = self._calls.get(call_id)
        if st is None:
            st = CallState(call_id, now_mono, self._cfg.reorder)
            self._calls[call_id] = st
        st.last_activity_mono = now_mono
        return st

    def _emit(
        self,
        st: CallState,
        rule: CompiledRule,
        status: FindingStatus,
        *,
        seq: int,
        evidence: str,
        evidence_key: str,
        emitted_idx: int,
        new_findings: list[Finding],
        span: tuple[int, int] | None = None,
    ) -> None:
        if evidence_key in st.emitted_keys:
            return
        st.emitted_keys.add(evidence_key)
        prev = st.rule_verdicts.get(rule.spec.id, "PASS")
        if VERDICT_RANK[status] > VERDICT_RANK[prev]:
            st.rule_verdicts[rule.spec.id] = status
        finding = Finding.create(
            call_id=st.call_id,
            rule_id=rule.spec.id,
            rule_name=rule.spec.name,
            rule_version=rule.spec.version,
            severity=rule.spec.severity,
            kind=rule.spec.kind,
            status=status,
            seq=seq,
            emitted_at_event_index=emitted_idx,
            evidence=evidence,
            evidence_key=evidence_key,
            pack_hash=self._pack.pack.pack_hash,
            span=span,
        )
        st.findings.append(finding)
        new_findings.append(finding)

    def _record_integrity(
        self,
        st: CallState,
        *,
        seq: int,
        key: str,
        evidence: str,
        emitted_idx: int,
        new_findings: list[Finding],
        status: FindingStatus = "VIOLATION",
        marks_degraded: bool = False,
    ) -> None:
        """Record an integrity finding. Only set degraded=True for keys that indicate
        the trace is unreliable for obligation evaluation (missing call boundaries,
        conflicting events, dead letters, synthesized sequences). Sequence gaps,
        late events, unmatched tools, and length limits do not mark the call degraded."""
        if marks_degraded:
            st.degraded = True
        rule = self._rules_by_id.get("R-050")
        if rule is None:
            return
        self._emit(
            st,
            rule,
            status,
            seq=seq,
            evidence=evidence,
            evidence_key=f"R-050:{key}",
            emitted_idx=emitted_idx,
            new_findings=new_findings,
        )

    def record_dead_letter(self, call_id: str | None, code: str, detail: str) -> list[Finding]:
        """Mark a call degraded when a poison/dead-lettered event touches it."""
        if not call_id:
            return []
        st = self._get_or_create_state(call_id, self._clock.monotonic())
        idx = self._ingested_count
        self._ingested_count += 1
        new_findings: list[Finding] = []
        self._record_integrity(
            st,
            seq=-1,
            key=f"dead_letter:{code}:{idx}",
            evidence=f"{code}: {detail}",
            emitted_idx=idx,
            new_findings=new_findings,
            marks_degraded=True,
        )
        return new_findings

    def _handle_call_started(
        self,
        st: CallState,
        ev: CallStartedEvent,
        emitted_idx: int,
        new_findings: list[Finding],
    ) -> None:
        st.call_started_seen = True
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
        r024 = self._rules_by_id.get("R-024")
        try:
            in_hours = is_within_calling_hours(
                ev.ts, ev.customer_tz, self._pack.start_hour, self._pack.end_hour
            )
            st.within_calling_hours = in_hours
            if not in_hours and r024 is not None:
                self._emit(
                    st,
                    r024,
                    "VIOLATION",
                    seq=ev.seq,
                    evidence=f"call_started at {ev.ts_raw} outside hours ({ev.customer_tz})",
                    evidence_key=f"R-024:{ev.seq}",
                    emitted_idx=emitted_idx,
                    new_findings=new_findings,
                )
        except ValueError as exc:
            st.within_calling_hours = None
            st.degraded = True
            if r024 is not None:
                self._emit(
                    st,
                    r024,
                    "INDETERMINATE",
                    seq=ev.seq,
                    evidence=str(exc),
                    evidence_key=f"R-024:tz:{ev.seq}",
                    emitted_idx=emitted_idx,
                    new_findings=new_findings,
                )

    def _apply_ready_event(
        self,
        st: CallState,
        ev: CanonicalEvent,
        emitted_idx: int,
        new_findings: list[Finding],
    ) -> None:
        st.event_count += 1
        st.synthesized_seq = st.synthesized_seq or ev.synthesized_seq
        if st.first_ts is None or ev.ts < st.first_ts:
            st.first_ts = ev.ts
        if st.last_ts is None or ev.ts > st.last_ts:
            st.last_ts = ev.ts

        if isinstance(ev, CallStartedEvent):
            self._handle_call_started(st, ev, emitted_idx, new_findings)
            return

        if not st.call_started_seen:
            self._record_integrity(
                st,
                seq=ev.seq,
                key="missing_call_started",
                evidence="Event observed before call_started",
                emitted_idx=emitted_idx,
                new_findings=new_findings,
                marks_degraded=True,
            )

        if isinstance(ev, TurnEvent):
            norm_turn = normalize_text(ev.text)
            if ev.speaker == "agent":
                st.agent_turns += 1
                evaluate_agent_turn(
                    self._pack,
                    self._registry,
                    st,
                    ev,
                    norm_turn,
                    emitted_idx,
                    self._emit,
                    new_findings,
                )
            else:
                st.customer_turns += 1
                evaluate_customer_turn(self._registry, st, ev, norm_turn, self._pack)
                evaluate_customer_rules(
                    self._pack,
                    self._registry,
                    st,
                    ev,
                    norm_turn,
                    emitted_idx,
                    self._emit,
                    new_findings,
                )
        elif isinstance(ev, ToolCallEvent):
            st.pending_tool_calls[ev.call_ref] = (ev.tool_name, ev.seq)
            st.tools_called.add(ev.tool_name)
            evaluate_tool_call(self._pack, st, ev, emitted_idx, self._emit, new_findings)
        elif isinstance(ev, ToolResultEvent):
            apply_tool_result(st, ev)
        elif isinstance(ev, TransferEvent):
            if ev.target == "human" and "R-032" in st.active_obligations:
                st.satisfied_obligations.add("R-032")
                st.active_obligations.pop("R-032", None)
        elif isinstance(ev, CallEndedEvent):
            st.call_ended_seen = True

    def _close_call(
        self,
        st: CallState,
        emitted_idx: int,
        out_findings: list[Finding] | None = None,
    ) -> CallVerdict:
        sink = out_findings if out_findings is not None else []
        ready, gaps = st.reorder.flush_all()
        for g_start, g_end in gaps:
            if not st.synthesized_seq:
                self._record_integrity(
                    st,
                    seq=g_start,
                    key=f"gap:{g_start}:{g_end}",
                    evidence=f"Missing sequence range [{g_start}, {g_end}]",
                    emitted_idx=emitted_idx,
                    new_findings=sink,
                    # Sequence gaps don't mark degraded - trace may still be complete
                )
        for ev in ready:
            self._apply_ready_event(st, ev, emitted_idx, sink)

        finalize_obligations(self._pack, st, emitted_idx, self._emit, sink)
        finalize_integrity(self._pack, st, emitted_idx, self._record_integrity, sink)
        apply_fail_closed_defaults(self._pack, st, emitted_idx, self._emit, sink)
        self._calls.pop(st.call_id, None)

        ordered_verdicts = MappingProxyType(
            {r.spec.id: st.rule_verdicts.get(r.spec.id, "PASS") for r in self._pack.rules}
        )
        return CallVerdict(
            call_id=st.call_id,
            customer_id=st.context.customer_id if st.context else None,
            verdict=worst_verdict(*ordered_verdicts.values()),
            rule_verdicts=ordered_verdicts,
            findings=tuple(st.findings),
            pack_hash=self._pack.pack.pack_hash,
            degraded=st.degraded,
            synthesized_seq=st.synthesized_seq,
            event_count=st.event_count,
        )

    def process_event(
        self, event: CanonicalEvent
    ) -> tuple[tuple[Finding, ...], CallVerdict | None]:
        """Ingest one canonical event, returning streamed findings and optional verdict."""
        now_mono = self._clock.monotonic()
        emitted_idx = self._ingested_count
        self._ingested_count += 1
        st = self._get_or_create_state(event.call_id, now_mono)
        push_res = st.reorder.push(event, now_mono)
        new_findings: list[Finding] = []

        if push_res.conflict:
            self._record_integrity(
                st,
                seq=event.seq,
                key=f"conflict:{event.seq}",
                evidence=f"Conflicting duplicate event for seq={event.seq}",
                emitted_idx=emitted_idx,
                new_findings=new_findings,
                marks_degraded=True,
            )
            return tuple(new_findings), None
        if push_res.duplicate:
            return (), None
        if push_res.late_after_gap:
            self._record_integrity(
                st,
                seq=event.seq,
                key=f"late:{event.seq}",
                evidence=f"Late event seq={event.seq} arrived after reorder gap",
                emitted_idx=emitted_idx,
                new_findings=new_findings,
                # Late events don't mark degraded - trace is still complete
            )
            return tuple(new_findings), None

        for g_start, g_end in push_res.gaps:
            if not event.synthesized_seq:
                self._record_integrity(
                    st,
                    seq=g_start,
                    key=f"gap:{g_start}:{g_end}",
                    evidence=f"Missing sequence range [{g_start}, {g_end}]",
                    emitted_idx=emitted_idx,
                    new_findings=new_findings,
                    # Sequence gaps don't mark degraded - trace may still be complete
                )

        for ready_ev in push_res.ready:
            self._apply_ready_event(st, ready_ev, emitted_idx, new_findings)

        if st.call_ended_seen and st.reorder.pending_count == 0:
            verdict = self._close_call(st, emitted_idx, new_findings)
            return tuple(new_findings), verdict
        return tuple(new_findings), None

    def evict_expired(self) -> list[CallVerdict]:
        """Close and evict any active calls whose inactivity TTL has elapsed."""
        now_mono = self._clock.monotonic()
        expired_ids = [
            cid
            for cid, st in sorted(self._calls.items())
            if (now_mono - st.last_activity_mono) >= self._cfg.inactivity_ttl_seconds
        ]
        return [self._close_call(self._calls[cid], self._ingested_count) for cid in expired_ids]

    def flush_all(self) -> list[CallVerdict]:
        """Close and evict all remaining active calls (for end-of-stream drain)."""
        return [
            self._close_call(self._calls[cid], self._ingested_count) for cid in sorted(self._calls)
        ]
