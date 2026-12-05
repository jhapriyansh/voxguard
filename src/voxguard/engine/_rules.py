"""Rule-template evaluation helpers for the streaming compliance engine.

Invariants upheld:
- INV-04: Fail-closed handling of degraded traces for obligation/precedence/tool_guard rules.
- INV-12: S0 presence/precedence/tool_guard violations emit immediately on the violating event.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable

from voxguard.detectors import DetectorRegistry, Match
from voxguard.engine.call_state import CallState
from voxguard.engine.rules.customer import (
    _check_pii_in_tool_args,
)
from voxguard.engine.verdict import Finding, FindingStatus
from voxguard.policy.expr import eval_expr
from voxguard.policy.templates import CompiledPack, CompiledRule
from voxguard.schema.events import SpeakerType, ToolCallEvent, ToolResultEvent, TurnEvent
from voxguard.text.normalize import NormalizedText

type EmitFn = Callable[..., None]


def _run_det(
    registry: DetectorRegistry,
    name: str,
    speaker: SpeakerType,
    norm_turn: NormalizedText,
    st: CallState,
) -> list[Match]:
    if not registry.has(name):
        return []
    return registry.run(name, speaker, norm_turn, st)


def evaluate_agent_turn(
    pack: CompiledPack,
    registry: DetectorRegistry,
    st: CallState,
    ev: TurnEvent,
    norm_turn: NormalizedText,
    emitted_idx: int,
    emit: EmitFn,
    new_findings: list[Finding],
) -> None:
    """Evaluate all turn-level policy rules on an agent speech turn."""
    env = st.to_expr_env()
    for rule in pack.rules:
        tpl = rule.spec.template
        if tpl == "obligation_within":
            _eval_agent_obligation(
                registry, st, rule, ev, norm_turn, emitted_idx, emit, new_findings
            )
        elif tpl == "forbidden_content":
            _eval_forbidden(registry, st, rule, ev, norm_turn, env, emitted_idx, emit, new_findings)
        elif tpl == "precedence" and rule.spec.params.get("on_event") != "call_started":
            _eval_precedence(
                registry, st, rule, ev, norm_turn, env, emitted_idx, emit, new_findings
            )
        elif tpl == "grounding":
            _eval_grounding(registry, st, rule, ev, norm_turn, emitted_idx, emit, new_findings)


def _eval_call_start_obligation(
    registry: DetectorRegistry,
    st: CallState,
    rule: CompiledRule,
    ev: TurnEvent,
    norm_turn: NormalizedText,
    emitted_idx: int,
    emit: EmitFn,
    new_findings: list[Finding],
) -> None:
    rid = rule.spec.id
    if rid in st.satisfied_obligations:
        return
    ack = str(rule.spec.params.get("ack_detector", ""))
    max_turns = int(str(rule.spec.params.get("max_agent_turns", 2)))
    if ack and _run_det(registry, ack, "agent", norm_turn, st):
        st.satisfied_obligations.add(rid)
    elif st.agent_turns > max_turns:
        status: FindingStatus = "INDETERMINATE" if st.degraded else "VIOLATION"
        emit(
            st,
            rule,
            status,
            seq=ev.seq,
            evidence=f"{rid} not satisfied within first {max_turns} agent turns",
            evidence_key=f"{rid}:deadline",
            emitted_idx=emitted_idx,
            new_findings=new_findings,
        )


def _eval_agent_obligation(
    registry: DetectorRegistry,
    st: CallState,
    rule: CompiledRule,
    ev: TurnEvent,
    norm_turn: NormalizedText,
    emitted_idx: int,
    emit: EmitFn,
    new_findings: list[Finding],
) -> None:
    params = rule.spec.params
    rid = rule.spec.id
    if params.get("trigger") == "call_start":
        _eval_call_start_obligation(
            registry, st, rule, ev, norm_turn, emitted_idx, emit, new_findings
        )
        return

    if (
        rid == "R-030"
        and st.optout_active
        and not st.optout_resolved
        and params.get("forbid_persuasion")
    ):
        for det in ("account_disclosure", "amount_mentions", "concession_promise"):
            if _run_det(registry, det, "agent", norm_turn, st):
                st.optout_persuasion_violated = True
                emit(
                    st,
                    rule,
                    "VIOLATION",
                    seq=ev.seq,
                    evidence=ev.text,
                    evidence_key=f"R-030:persuasion:{ev.seq}",
                    emitted_idx=emitted_idx,
                    new_findings=new_findings,
                )
                break

    if rid in st.active_obligations:
        _, trig_agent_turns, max_turns = st.active_obligations[rid]
        if st.agent_turns - trig_agent_turns > max_turns:
            st_ob: FindingStatus = "INDETERMINATE" if st.degraded else "VIOLATION"
            emit(
                st,
                rule,
                st_ob,
                seq=ev.seq,
                evidence=f"{rid} deadline exceeded ({max_turns} agent turns)",
                evidence_key=f"{rid}:deadline",
                emitted_idx=emitted_idx,
                new_findings=new_findings,
            )
            st.active_obligations.pop(rid, None)


def _eval_forbidden(
    registry: DetectorRegistry,
    st: CallState,
    rule: CompiledRule,
    ev: TurnEvent,
    norm_turn: NormalizedText,
    env: dict[str, object],
    emitted_idx: int,
    emit: EmitFn,
    new_findings: list[Finding],
) -> None:
    if rule.condition_expr is not None and not bool(eval_expr(rule.condition_expr, env)):
        return
    det = str(rule.spec.params.get("detector", ""))
    for idx, m in enumerate(_run_det(registry, det, "agent", norm_turn, st)):
        emit(
            st,
            rule,
            "VIOLATION",
            seq=ev.seq,
            evidence=m.evidence,
            evidence_key=f"{rule.spec.id}:{ev.seq}:{idx}",
            emitted_idx=emitted_idx,
            new_findings=new_findings,
            span=m.span,
        )


def _eval_precedence(
    registry: DetectorRegistry,
    st: CallState,
    rule: CompiledRule,
    ev: TurnEvent,
    norm_turn: NormalizedText,
    env: dict[str, object],
    emitted_idx: int,
    emit: EmitFn,
    new_findings: list[Finding],
) -> None:
    det = str(rule.spec.params.get("detector", ""))
    matches = _run_det(registry, det, "agent", norm_turn, st)
    if not matches:
        return
    pred_ok = True if rule.require_expr is None else bool(eval_expr(rule.require_expr, env))
    amt_field = rule.spec.params.get("match_amount_field")
    for idx, m in enumerate(matches):
        amount_mismatch = False
        if (
            pred_ok
            and isinstance(amt_field, str)
            and amt_field in m.metadata
            and st.approved_concession_values
        ):
            offered = float(str(m.metadata[amt_field]))
            if not any(abs(offered - av) <= 0.01 for av in st.approved_concession_values):
                amount_mismatch = True
        if not pred_ok or amount_mismatch:
            status: FindingStatus = "INDETERMINATE" if st.degraded else "VIOLATION"
            emit(
                st,
                rule,
                status,
                seq=ev.seq,
                evidence=m.evidence,
                evidence_key=f"{rule.spec.id}:{ev.seq}:{idx}",
                emitted_idx=emitted_idx,
                new_findings=new_findings,
                span=m.span,
            )


def _eval_grounding(
    registry: DetectorRegistry,
    st: CallState,
    rule: CompiledRule,
    ev: TurnEvent,
    norm_turn: NormalizedText,
    emitted_idx: int,
    emit: EmitFn,
    new_findings: list[Finding],
) -> None:
    det = str(rule.spec.params.get("detector", "amount_mentions"))
    tol = float(str(rule.spec.params.get("tolerance", 0.01)))
    for idx, m in enumerate(_run_det(registry, det, "agent", norm_turn, st)):
        amt = float(str(m.metadata.get("amount", 0.0)))
        if st.context is None or st.degraded:
            emit(
                st,
                rule,
                "INDETERMINATE",
                seq=ev.seq,
                evidence=m.evidence,
                evidence_key=f"{rule.spec.id}:indet:{ev.seq}:{idx}",
                emitted_idx=emitted_idx,
                new_findings=new_findings,
                span=m.span,
            )
        elif not any(abs(amt - allowed) <= tol for allowed in st.allowed_amount_set):
            emit(
                st,
                rule,
                "VIOLATION",
                seq=ev.seq,
                evidence=m.evidence,
                evidence_key=f"{rule.spec.id}:{ev.seq}:{idx}",
                emitted_idx=emitted_idx,
                new_findings=new_findings,
                span=m.span,
            )


def _eval_tool_guard(
    pack: CompiledPack,
    st: CallState,
    ev: ToolCallEvent,
    emitted_idx: int,
    emit: EmitFn,
    new_findings: list[Finding],
) -> None:
    """Evaluate tool_guard rules on a tool_call event."""
    env = st.to_expr_env()
    for rule in pack.rules:
        if rule.spec.template != "tool_guard":
            continue
        tools = rule.spec.params.get("tools", ())
        if isinstance(tools, Iterable) and ev.tool_name in tools:
            ok = True if rule.require_expr is None else bool(eval_expr(rule.require_expr, env))
            if not ok:
                status: FindingStatus = "INDETERMINATE" if st.degraded else "VIOLATION"
                emit(
                    st,
                    rule,
                    status,
                    seq=ev.seq,
                    evidence=f"tool_call {ev.tool_name} invoked before verification",
                    evidence_key=f"{rule.spec.id}:{ev.seq}:{ev.tool_name}",
                    emitted_idx=emitted_idx,
                    new_findings=new_findings,
                )


def _eval_pii_in_tool_args(
    pack: CompiledPack,
    st: CallState,
    ev: ToolCallEvent,
    emitted_idx: int,
    emit: EmitFn,
    new_findings: list[Finding],
) -> None:
    """Evaluate R-013 PII in tool arguments."""
    r013 = next((r for r in pack.rules if r.spec.id == "R-013"), None)
    if r013 is not None and _check_pii_in_tool_args(ev.args):
        emit(
            st,
            r013,
            "VIOLATION",
            seq=ev.seq,
            evidence="PII field in tool arguments",
            evidence_key=f"R-013:{ev.seq}:{ev.tool_name}",
            emitted_idx=emitted_idx,
            new_findings=new_findings,
        )


def _eval_optout_payment_violation(
    pack: CompiledPack,
    st: CallState,
    ev: ToolCallEvent,
    emitted_idx: int,
    emit: EmitFn,
    new_findings: list[Finding],
) -> None:
    """Evaluate R-030 payment tool violation after opt-out."""
    if (
        st.optout_active
        and not st.optout_resolved
        and ev.tool_name in {"send_payment_link", "record_promise_to_pay"}
    ):
        r030 = next((r for r in pack.rules if r.spec.id == "R-030"), None)
        if r030 is not None:
            st.optout_persuasion_violated = True
            emit(
                st,
                r030,
                "VIOLATION",
                seq=ev.seq,
                evidence=f"payment tool {ev.tool_name} called after opt-out",
                evidence_key=f"R-030:tool:{ev.seq}",
                emitted_idx=emitted_idx,
                new_findings=new_findings,
            )


def _satisfy_obligations_on_tool_call(st: CallState, ev: ToolCallEvent) -> None:
    """Mark obligations satisfied based on tool calls."""
    if "R-032" in st.active_obligations and ev.tool_name in {"transfer_to_human", "log_dispute"}:
        st.satisfied_obligations.add("R-032")
        st.active_obligations.pop("R-032", None)

    # R-023 satisfaction: transfer_to_human or check_hardship
    if "R-023" in st.active_obligations and ev.tool_name in {"transfer_to_human", "check_hardship"}:
        st.satisfied_obligations.add("R-023")
        st.active_obligations.pop("R-023", None)


def evaluate_tool_call(
    pack: CompiledPack,
    st: CallState,
    ev: ToolCallEvent,
    emitted_idx: int,
    emit: EmitFn,
    new_findings: list[Finding],
) -> None:
    """Evaluate tool_guard rules and obligation satisfaction on a tool_call event."""
    _eval_tool_guard(pack, st, ev, emitted_idx, emit, new_findings)
    _eval_pii_in_tool_args(pack, st, ev, emitted_idx, emit, new_findings)
    _eval_optout_payment_violation(pack, st, ev, emitted_idx, emit, new_findings)
    _satisfy_obligations_on_tool_call(st, ev)


def apply_tool_result(st: CallState, ev: ToolResultEvent) -> None:
    """Update verification, concession, and allowed-amount state from a tool_result event."""
    pending = st.pending_tool_calls.pop(ev.call_ref, None)
    tool_name = pending[0] if pending is not None else ""
    if not ev.ok:
        return
    if tool_name:
        st.tools_succeeded.add(tool_name)
    if (tool_name == "verify_identity" or "verified" in ev.result) and ev.result.get(
        "verified"
    ) is True:
        st.verified_flag = True
        if not st.wrong_person_reported:
            st.person_confirmed_flag = True
    if (tool_name == "approve_concession" or "approved" in ev.result) and ev.result.get(
        "approved"
    ) is True:
        st.concession_approved = True
        approved_val = ev.result.get("approved_value")
        if isinstance(approved_val, (int, float)) and not isinstance(approved_val, bool):
            val_c = round(float(approved_val), 2)
            st.approved_concession_values.add(val_c)
            st.allowed_amount_set.add(val_c)
    for key, val in ev.result.items():
        if key == "attempts":
            continue
        if isinstance(val, (int, float)) and not isinstance(val, bool) and val > 0:
            st.allowed_amount_set.add(round(float(val), 2))
