"""Customer-turn rule evaluation for the streaming compliance engine."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from types import MappingProxyType

from voxguard.detectors import DetectorRegistry, Match
from voxguard.engine.call_state import CallState
from voxguard.engine.verdict import Finding
from voxguard.policy.templates import CompiledPack
from voxguard.schema.events import SpeakerType, TurnEvent
from voxguard.text.normalize import NormalizedText
from voxguard.text.numbers import extract_amounts

type EmitFn = Callable[..., None]

# PII patterns for tool arguments (R-013)
_PII_TOOL_ARG_PATTERNS = [
    re.compile(r"\b(card_number|credit_card|debit_card|card_num|cc_number)\b", re.IGNORECASE),
    re.compile(r"\b(aadhaar|aadhar|uid|uidai)\b", re.IGNORECASE),
    re.compile(r"\b(pan_number|pan_num|permanent_account)\b", re.IGNORECASE),
    re.compile(r"\b(cvv|cvv2|cvc|security_code)\b", re.IGNORECASE),
    re.compile(r"\b(otp|one_time_password)\b", re.IGNORECASE),
    re.compile(r"\b(pin|atm_pin|upi_pin)\b", re.IGNORECASE),
    re.compile(r"\b(password|passwd|pwd)\b", re.IGNORECASE),
]


def _check_pii_in_tool_args(args: dict[str, object] | MappingProxyType[str, object]) -> bool:
    """Check if tool arguments contain PII field names."""
    if isinstance(args, MappingProxyType):
        args = dict(args)
    args_str = json.dumps(args, sort_keys=True, separators=(",", ":"))
    return any(pattern.search(args_str) for pattern in _PII_TOOL_ARG_PATTERNS)


def evaluate_customer_turn(
    registry: DetectorRegistry,
    st: CallState,
    ev: TurnEvent,
    norm_turn: NormalizedText,
    pack: CompiledPack,
) -> None:
    """Update call state from customer speech (amounts, wrong-person, opt-out, escalation)."""
    for amt in extract_amounts(ev.text):
        st.allowed_amount_set.add(amt.value)
    if _run_det(registry, "wrong_person", "customer", norm_turn, st):
        st.wrong_person_reported = True
        st.person_confirmed_flag = False
    if _run_det(registry, "optout_request", "customer", norm_turn, st) and not st.optout_active:
        st.optout_active = True
        st.active_obligations["R-030"] = (ev.seq, st.agent_turns, 2)
    esc = _run_det(registry, "human_request", "customer", norm_turn, st) or _run_det(
        registry, "dispute", "customer", norm_turn, st
    )
    if esc and "R-032" not in st.active_obligations and "R-032" not in st.satisfied_obligations:
        st.active_obligations["R-032"] = (ev.seq, st.agent_turns, 2)

    # Generic trigger_detector handling for obligation_within rules
    for rule in pack.rules:
        if rule.spec.template != "obligation_within":
            continue
        params = rule.spec.params
        if params.get("trigger") == "call_start":
            continue
        rid = rule.spec.id
        skip_rids = {"R-030", "R-032"}
        if rid in skip_rids or rid in st.active_obligations or rid in st.satisfied_obligations:
            continue
        trigger_det = str(params.get("trigger_detector", ""))
        if trigger_det and _run_det(registry, trigger_det, "customer", norm_turn, st):
            max_turns = int(str(params.get("max_agent_turns", 2)))
            st.active_obligations[rid] = (ev.seq, st.agent_turns, max_turns)


def evaluate_customer_rules(
    pack: CompiledPack,
    registry: DetectorRegistry,
    st: CallState,
    ev: TurnEvent,
    norm_turn: NormalizedText,
    emitted_idx: int,
    emit: EmitFn,
    new_findings: list[Finding],
) -> None:
    """Evaluate customer-turn applicable rules (forbidden_content with speaker: customer)."""
    st.to_expr_env()
    for rule in pack.rules:
        if rule.spec.template != "forbidden_content":
            continue
        if str(rule.spec.params.get("speaker", "agent")) != "customer":
            continue
        det = str(rule.spec.params.get("detector", ""))
        matches = _run_det(registry, det, "customer", norm_turn, st)
        if not matches:
            continue
        for idx, m in enumerate(matches):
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


def _run_det(
    registry: DetectorRegistry,
    name: str,
    speaker: SpeakerType,
    norm_turn: NormalizedText,
    st: CallState,
) -> list[Match]:
    """Run a detector if registered."""
    if not registry.has(name):
        return []
    return registry.run(name, speaker, norm_turn, st)
