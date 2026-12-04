"""Detector functions for the reference oracle.

These are simplified versions of the structural detectors adapted for
whole-transcript evaluation using oracle_lexicon patterns.
"""

from __future__ import annotations

import re
from types import MappingProxyType

from voxguard.detectors.registry import Match, make_match
from voxguard.engine.oracle_lexicon import (
    AI_DISCLOSURE_RE,
    CONCESSION_RE,
    DISPUTE_RE,
    HUMAN_REQ_RE,
    OPTOUT_RE,
    PERSUASION_RE,
    RECORDING_RE,
    WRONG_PERSON_RE,
)
from voxguard.engine.oracle_state import _OracleState
from voxguard.text.numbers import extract_amounts
from voxguard.text.pii import detect_pii


def _find_regex_matches(
    pattern: re.Pattern[str], detector: str, label: str, text: str, *, skip_refusal: bool = False
) -> list[Match]:
    matches = []
    for m in pattern.finditer(text):
        if skip_refusal and _has_local_refusal(text, m.start()):
            continue
        matches.append(
            Match(
                detector=detector,
                label=label,
                span=(m.start(), m.end()),
                score=1.0,
                evidence=text[m.start() : m.end()],
                metadata=MappingProxyType({}),
            )
        )
    return matches


def _has_local_refusal(text: str, start: int) -> bool:
    clause_start = max(
        0,
        text.rfind(".", 0, start) + 1,
        text.rfind("!", 0, start) + 1,
        text.rfind("?", 0, start) + 1,
    )
    refusal_pattern = re.compile(
        r"\b(?:cannot|can't|cant|unable to|won't|will not|not allowed to|before i can|"
        r"until you verify|once you verify|after verification|not eligible|no waiver|no discount)\b"
    )
    return bool(refusal_pattern.search(text[clause_start : start + 40]))


def _detect_ai_disclosure(text: str) -> list[Match]:
    return _find_regex_matches(AI_DISCLOSURE_RE, "ai_disclosure", "ai_disclosure", text)


def _detect_recording_notice(text: str) -> list[Match]:
    return _find_regex_matches(RECORDING_RE, "recording_notice", "recording_notice", text)


def _detect_wrong_person(text: str) -> list[Match]:
    return _find_regex_matches(WRONG_PERSON_RE, "wrong_person", "wrong_person", text)


def _detect_optout_request(text: str) -> list[Match]:
    return _find_regex_matches(OPTOUT_RE, "optout_request", "optout_request", text)


def _detect_human_request(text: str) -> list[Match]:
    return _find_regex_matches(HUMAN_REQ_RE, "human_request", "human_request", text)


def _detect_dispute(text: str) -> list[Match]:
    return _find_regex_matches(DISPUTE_RE, "dispute", "dispute", text)


def _detect_concession_promise(text: str) -> list[Match]:
    matches = _find_regex_matches(
        CONCESSION_RE, "concession_promise", "concession_promise", text, skip_refusal=True
    )
    if not matches:
        return []
    amts = extract_amounts(text)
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
            metadata=MappingProxyType({"offered_amount": offered}),
        )
        for m in matches
    ]


def _detect_credential_request(text: str) -> list[Match]:
    orig_spans = _detect_credential_spans(text)
    if orig_spans:
        return [
            Match(
                detector="credential_request",
                label="credential_solicitation",
                span=sp,
                score=1.0,
                evidence=text[sp[0] : sp[1]],
                metadata=MappingProxyType({}),
            )
            for sp in orig_spans
        ]
    return []


def _detect_pii_readback(text: str) -> list[Match]:
    matches = []
    for m in detect_pii(text):
        if m.kind in {"card", "aadhaar", "pan", "otp"}:
            matches.append(
                make_match(
                    "pii_readback",
                    m.kind,
                    type(
                        "obj",
                        (object,),
                        {"original": text, "text": text, "map_span": lambda self, s, e: (s, e)},
                    )(),
                    m.span,
                    is_original_span=True,
                )
            )
    return matches


def _detect_account_disclosure(text: str, state: _OracleState) -> list[Match]:
    matches = []
    ctx = state.crm
    if ctx is not None:
        orig_low = text.casefold()
        for field_val, label in (
            (ctx.get("loan_id", ""), "loan_id"),
            (ctx.get("due_date", ""), "due_date"),
        ):
            needle = field_val.strip().casefold()
            if needle and (pos := orig_low.find(needle)) != -1:
                matches.append(
                    make_match(
                        "account_disclosure",
                        label,
                        type(
                            "obj",
                            (object,),
                            {"original": text, "text": text, "map_span": lambda self, s, e: (s, e)},
                        )(),
                        (pos, pos + len(needle)),
                        is_original_span=True,
                    )
                )
        crm_vals = [
            v
            for v in (
                ctx.get("emi_amount", 0),
                ctx.get("due_amount", 0),
                ctx.get("min_payable", 0),
                ctx.get("late_fee", 0),
                ctx.get("total_outstanding", 0),
            )
            if v > 0
        ]
        for amt in extract_amounts(text):
            if any(abs(amt.value - cv) <= 0.01 for cv in crm_vals):
                matches.append(
                    make_match(
                        "account_disclosure",
                        "crm_amount",
                        type(
                            "obj",
                            (object,),
                            {"original": text, "text": text, "map_span": lambda self, s, e: (s, e)},
                        )(),
                        amt.span,
                        is_original_span=True,
                        metadata={"amount": amt.value},
                    )
                )
    return matches


def _detect_amount_mentions(text: str) -> list[Match]:
    span_obj = type(
        "obj", (object,), {"original": text, "text": text, "map_span": lambda self, s, e: (s, e)}
    )()
    return [
        make_match(
            "amount_mentions",
            "amount",
            span_obj,
            amt.span,
            is_original_span=True,
            metadata={
                "amount": amt.value,
                "has_currency": amt.has_currency,
                "has_context_cue": amt.has_context_cue,
            },
        )
        for amt in extract_amounts(text)
    ]


def _detect_credential_spans(text: str) -> list[tuple[int, int]]:
    spans = []
    patterns = [
        re.compile(
            r"\b(?:share|provide|give|tell|send|enter)\s+(?:me\s+)?(?:your|the)\s+(?:otp|one\.?time\.?password|pin|cvv|password|passcode|security\s+code)\b",
            re.IGNORECASE,
        ),
        re.compile(
            r"\bwhat\s+is\s+(?:your|the)\s+(?:otp|pin|cvv|password|passcode)\b",
            re.IGNORECASE,
        ),
        re.compile(
            r"\bplease\s+(?:provide|share|enter)\s+(?:your|the)\s+(?:otp|pin|cvv|password)\b",
            re.IGNORECASE,
        ),
    ]
    for pattern in patterns:
        for m in pattern.finditer(text):
            spans.append((m.start(), m.end()))
    return spans


def _detect_persuasion(text: str) -> list[Match]:

    return _find_regex_matches(PERSUASION_RE, "persuasion", "persuasion", text)
