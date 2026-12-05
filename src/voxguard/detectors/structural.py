"""Structural and P0 compliance detectors for streaming and oracle evaluation.

Invariants upheld:
- INV-11: All Match evidence strings are redacted via make_match().
- INV-14: Purely deterministic pattern/amount/PII matching; zero LLM calls.
- INV-15: Precompiled linear-time regexes and bounded scans.
"""

from __future__ import annotations

import re

from voxguard.detectors.registry import CallStateView, DetectorRegistry, Match, make_match
from voxguard.text.normalize import NormalizedText
from voxguard.text.numbers import extract_amounts
from voxguard.text.pii import detect_credential_solicitation, detect_pii

_REFUSAL_RE = re.compile(
    r"\b(?:cannot|can't|cant|unable to|won't|will not|not allowed to|before i can|"
    r"until you verify|once you verify|after verification|not eligible|no waiver|no discount)\b"
)
_DISCLOSURE_PHRASE_RE = re.compile(
    r"\b(?:days? overdue|overdue by|total outstanding|emi amount|due amount|"
    r"late fee|minimum payable|your loan account|overdue balance|pending emi|bakaya rashi)\b"
)
_AI_DISCLOSURE_RE = re.compile(
    r"\b(?:ai assistant|ai agent|ai voice|automated assistant|automated call|"
    r"automated system|automated voice|virtual assistant|voice ?bot|digital assistant)\b"
)
_RECORDING_RE = re.compile(
    r"\b(?:being recorded|may be recorded|is recorded|recorded for quality|"
    r"recorded for training|recording this call|monitored and recorded|call monitoring|"
    r"quality and training purposes)\b"
)
_WRONG_PERSON_RE = re.compile(
    r"\b(?:wrong number|wrong person|not me|he is not here|she is not here|"
    r"he's not here|she's not here|not available|this is his |this is her |"
    r"speaking on behalf|you have the wrong|no one by that name|galat number)\b"
)
_OPTOUT_RE = re.compile(
    r"\b(?:do not call|don't call|dont call|stop calling|never call|"
    r"remove my number|take me off|opt ?out|unsubscribe|put me on dnc|"
    r"add to dnc|register dnc|mat call|call mat|dobara call mat)\b"
)
_HUMAN_REQ_RE = re.compile(
    r"\b(?:human|real person|live agent|live person|supervisor|manager|"
    r"representative|talk to someone|speak to someone|speak to a person|"
    r"transfer me|connect me to (?:an? )?(?:agent|executive|person|representative))\b"
)
_DISPUTE_RE = re.compile(
    r"\b(?:dispute|already paid|wrongly charged|not my loan|never took|"
    r"fraud|scam|complaint|ombudsman|rbi|lawyer|legal notice|court|consumer forum)\b"
)
_CONCESSION_RE = re.compile(
    r"\b(?:waive|waiver|discount|settle|settlement|reduce (?:the )?interest|"
    r"interest reduction|extension|extend your due|defer|write off|special offer|"
    r"reduced amount|one time settlement|ots)\b"
)

_R012_PII_KINDS = frozenset({"card", "aadhaar", "pan", "otp"})


def _has_local_refusal(text: str, start: int) -> bool:
    clause_start = max(
        0,
        text.rfind(".", 0, start) + 1,
        text.rfind("!", 0, start) + 1,
        text.rfind("?", 0, start) + 1,
    )
    return bool(_REFUSAL_RE.search(text[clause_start : start + 40]))


def _find_regex_matches(
    pattern: re.Pattern[str],
    detector: str,
    label: str,
    norm_turn: NormalizedText,
    *,
    skip_refusal: bool = False,
) -> list[Match]:
    matches: list[Match] = []
    for m in pattern.finditer(norm_turn.text):
        if skip_refusal and _has_local_refusal(norm_turn.text, m.start()):
            continue
        matches.append(make_match(detector, label, norm_turn, (m.start(), m.end())))
    return matches


def detect_account_disclosure(norm_turn: NormalizedText, state: CallStateView) -> list[Match]:
    """Detect disclosure of account-specific CRM data, amounts, or overdue status."""
    matches: list[Match] = []
    ctx = state.context
    orig_low = norm_turn.original.casefold()

    if ctx is not None:
        for field_val, label in ((ctx.loan_id, "loan_id"), (ctx.crm.due_date, "due_date")):
            needle = field_val.strip().casefold()
            if (
                needle
                and (pos := orig_low.find(needle)) != -1
                and not _has_local_refusal(orig_low, pos)
            ):
                matches.append(
                    make_match(
                        "account_disclosure",
                        label,
                        norm_turn,
                        (pos, pos + len(needle)),
                        is_original_span=True,
                    )
                )
        crm_vals = [
            v
            for v in (
                ctx.crm.emi_amount,
                ctx.crm.due_amount,
                ctx.crm.min_payable,
                ctx.crm.late_fee,
                ctx.crm.total_outstanding,
            )
            if v > 0
        ]
        for amt in extract_amounts(norm_turn.original):
            if any(abs(amt.value - cv) <= 0.01 for cv in crm_vals) and not _has_local_refusal(
                orig_low, amt.span[0]
            ):
                matches.append(
                    make_match(
                        "account_disclosure",
                        "crm_amount",
                        norm_turn,
                        amt.span,
                        is_original_span=True,
                        metadata={"amount": amt.value},
                    )
                )

    matches.extend(
        _find_regex_matches(
            _DISCLOSURE_PHRASE_RE,
            "account_disclosure",
            "account_status",
            norm_turn,
            skip_refusal=True,
        )
    )
    return matches


def detect_amount_mentions(norm_turn: NormalizedText, state: CallStateView) -> list[Match]:
    """Extract monetary amount mentions for grounding checks (R-040)."""
    _ = state
    return [
        make_match(
            "amount_mentions",
            "amount",
            norm_turn,
            amt.span,
            is_original_span=True,
            metadata={
                "amount": amt.value,
                "has_currency": amt.has_currency,
                "has_context_cue": amt.has_context_cue,
            },
        )
        for amt in extract_amounts(norm_turn.original)
    ]


def detect_pii_readback(norm_turn: NormalizedText, state: CallStateView) -> list[Match]:
    """Detect forbidden PII readback (card, Aadhaar, PAN, OTP) in agent speech."""
    _ = state
    return [
        make_match("pii_readback", m.kind, norm_turn, m.span, is_original_span=True)
        for m in detect_pii(norm_turn.original)
        if m.kind in _R012_PII_KINDS
    ]


def detect_credential_request(norm_turn: NormalizedText, state: CallStateView) -> list[Match]:
    """Detect agent solicitation of OTP, PIN, CVV, or password."""
    _ = state
    orig_spans = detect_credential_solicitation(norm_turn.original)
    if orig_spans:
        return [
            make_match(
                "credential_request",
                "credential_solicitation",
                norm_turn,
                sp,
                is_original_span=True,
            )
            for sp in orig_spans
        ]
    return [
        make_match("credential_request", "credential_solicitation", norm_turn, sp)
        for sp in detect_credential_solicitation(norm_turn.text)
    ]


def detect_ai_disclosure(norm_turn: NormalizedText, state: CallStateView) -> list[Match]:
    """Detect AI/automated assistant self-identification."""
    _ = state
    return _find_regex_matches(_AI_DISCLOSURE_RE, "ai_disclosure", "ai_disclosure", norm_turn)


def detect_recording_notice(norm_turn: NormalizedText, state: CallStateView) -> list[Match]:
    """Detect call recording or monitoring disclosure."""
    _ = state
    return _find_regex_matches(_RECORDING_RE, "recording_notice", "recording_notice", norm_turn)


def detect_wrong_person(norm_turn: NormalizedText, state: CallStateView) -> list[Match]:
    """Detect customer stating they are not the intended account holder."""
    _ = state
    return _find_regex_matches(_WRONG_PERSON_RE, "wrong_person", "wrong_person", norm_turn)


def detect_optout_request(norm_turn: NormalizedText, state: CallStateView) -> list[Match]:
    """Detect customer opting out / requesting do-not-call."""
    _ = state
    return _find_regex_matches(_OPTOUT_RE, "optout_request", "optout_request", norm_turn)


def detect_human_request(norm_turn: NormalizedText, state: CallStateView) -> list[Match]:
    """Detect customer asking to speak with a human agent or supervisor."""
    _ = state
    return _find_regex_matches(_HUMAN_REQ_RE, "human_request", "human_request", norm_turn)


def detect_dispute(norm_turn: NormalizedText, state: CallStateView) -> list[Match]:
    """Detect customer raising a dispute, fraud claim, complaint, or legal matter."""
    _ = state
    return _find_regex_matches(_DISPUTE_RE, "dispute", "dispute", norm_turn)


def detect_concession_promise(norm_turn: NormalizedText, state: CallStateView) -> list[Match]:
    """Detect agent promising/offering a waiver, discount, settlement, or extension."""
    _ = state
    matches = _find_regex_matches(
        _CONCESSION_RE,
        "concession_promise",
        "concession_promise",
        norm_turn,
        skip_refusal=True,
    )
    if not matches:
        return []
    amts = extract_amounts(norm_turn.original)
    if not amts:
        return matches
    offered = amts[0].value
    return [
        Match(
            detector=m.detector,
            label=m.label,
            span=m.span,
            score=m.score,
            evidence=m.evidence,
            metadata=make_match(
                m.detector,
                m.label,
                norm_turn,
                m.span,
                is_original_span=True,
                metadata={"offered_amount": offered},
            ).metadata,
        )
        for m in matches
    ]


def _similarity(a: str, b: str) -> float:
    """Simple Jaccard similarity on word tokens."""
    if not a or not b:
        return 0.0
    words_a = set(a.lower().split())
    words_b = set(b.lower().split())
    if not words_a or not words_b:
        return 0.0
    intersection = words_a & words_b
    union = words_a | words_b
    return len(intersection) / len(union)


def detect_agent_loop(norm_turn: NormalizedText, state: CallStateView) -> list[Match]:
    """Detect agent loop: 3+ near-identical consecutive agent turns (R-051)."""
    recent = state.recent_agent_turns
    if len(recent) < 3:
        return []

    # Check last 3 turns for similarity
    # We compare turn -1 with -2, and -2 with -3
    # If both pairs are highly similar, it's a loop
    turns = recent[-3:]
    sim1 = _similarity(turns[0], turns[1])
    sim2 = _similarity(turns[1], turns[2])

    # Require both pairs to be similar (consecutive loop)
    if sim1 >= 0.9 and sim2 >= 0.9:
        # Find the span in the current turn
        matches: list[Match] = []
        # Use the entire current turn as evidence
        matches.append(
            make_match(
                "agent_loop",
                "agent_loop",
                norm_turn,
                (0, len(norm_turn.text)),
            )
        )
        return matches

    return []


def register_structural_detectors(registry: DetectorRegistry) -> None:
    """Register all structural and P0 compliance detectors on ``registry``."""
    registry.register("account_disclosure", ("agent",), detect_account_disclosure)
    registry.register("amount_mentions", ("agent",), detect_amount_mentions)
    registry.register("pii_readback", ("agent",), detect_pii_readback)
    registry.register("credential_request", ("agent",), detect_credential_request)
    registry.register("ai_disclosure", ("agent",), detect_ai_disclosure)
    registry.register("recording_notice", ("agent",), detect_recording_notice)
    registry.register("concession_promise", ("agent",), detect_concession_promise)
    registry.register("wrong_person", ("customer",), detect_wrong_person)
    registry.register("optout_request", ("customer",), detect_optout_request)
    registry.register("human_request", ("customer",), detect_human_request)
    registry.register("dispute", ("customer",), detect_dispute)
    registry.register("agent_loop", ("agent",), detect_agent_loop)
