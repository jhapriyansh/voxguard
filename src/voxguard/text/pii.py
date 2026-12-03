"""PII detection (card, Aadhaar, PAN, phone, OTP), checksums, solicitation, and redaction.

Invariants upheld:
- INV-11: redact() is the single canonical redaction gate for all findings, logs, and dead letters.
- INV-15: Linear-time scanning and fixed-size checksum tables (no backtracking regexes).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal

type PiiKind = Literal["card", "aadhaar", "pan", "phone", "otp"]

_SPOKEN_DIGITS: MappingProxyType[str, str] = MappingProxyType(
    {
        "zero": "0",
        "oh": "0",
        "shunya": "0",
        "one": "1",
        "ek": "1",
        "two": "2",
        "three": "3",
        "teen": "3",
        "four": "4",
        "chaar": "4",
        "five": "5",
        "panch": "5",
        "paanch": "5",
        "six": "6",
        "che": "6",
        "chhe": "6",
        "seven": "7",
        "saat": "7",
        "eight": "8",
        "aath": "8",
        "nine": "9",
        "nau": "9",
    }
)

_VERHOEFF_D = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 2, 3, 4, 0, 6, 7, 8, 9, 5),
    (2, 3, 4, 0, 1, 7, 8, 9, 5, 6),
    (3, 4, 0, 1, 2, 8, 9, 5, 6, 7),
    (4, 0, 1, 2, 3, 9, 5, 6, 7, 8),
    (5, 9, 8, 7, 6, 0, 4, 3, 2, 1),
    (6, 5, 9, 8, 7, 1, 0, 4, 3, 2),
    (7, 6, 5, 9, 8, 2, 1, 0, 4, 3),
    (8, 7, 6, 5, 9, 3, 2, 1, 0, 4),
    (9, 8, 7, 6, 5, 4, 3, 2, 1, 0),
)
_VERHOEFF_P = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 5, 7, 6, 2, 8, 3, 0, 9, 4),
    (5, 8, 0, 3, 7, 9, 6, 1, 4, 2),
    (8, 9, 1, 6, 0, 4, 3, 5, 2, 7),
    (9, 4, 5, 3, 1, 2, 6, 8, 7, 0),
    (4, 2, 8, 6, 5, 7, 3, 9, 0, 1),
    (2, 7, 9, 3, 8, 0, 6, 4, 1, 5),
    (7, 0, 4, 6, 9, 1, 3, 2, 5, 8),
)

_PAN_RE = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]{5}\d{4}[A-Za-z](?![A-Za-z0-9])")
_PHONE_RE = re.compile(
    r"(?<!\d)(?:\+91[\s-]?[6-9]\d{4}[\s-]?\d{5}|[6-9]\d{4}[\s-]?\d{5}"
    r"|0\d{2,4}[\s-]\d{6,8}|1800[\s-]?\d{3}[\s-]?\d{4})(?!\d)"
)
_OTP_READBACK_RE = re.compile(
    r"\b(?:otp|one[\s-]?time[\s-]?password|verification[\s-]?code|passcode|cvv|cvc|pin(?!\s*code))\b"
    r"(?:\s+(?:number|no\.?))?(?:\s+(?:is|was))?[\"'\s:=:-]{1,6}(\d{3,8})\b",
    re.IGNORECASE,
)
_CRED_TOKEN_RE = re.compile(
    r"\b(?:otp|one[\s-]?time[\s-]?password|pin|mpin|upi\s+pin|atm\s+pin|cvv|cvc|password|passcode)\b",
    re.IGNORECASE,
)
_SOLICIT_VERB_RE = re.compile(
    r"\b(?:share|tell|give|provide|enter|type|read|confirm|say|send|bata|batao|bataiye|dijiye|bataye)\b",
    re.IGNORECASE,
)
_SOLICIT_NEG_RE = re.compile(
    r"\b(?:never|do\s+not|don't|dont|not\s+ask|won't\s+ask|mat)\b",
    re.IGNORECASE,
)
_DIGIT_OR_WORD_RE = re.compile(r"[0-9]+|[A-Za-z]+")

_REDACTION_TOKENS: MappingProxyType[PiiKind, str] = MappingProxyType(
    {
        "card": "[REDACTED_CARD]",
        "aadhaar": "[REDACTED_AADHAAR]",
        "pan": "[REDACTED_PAN]",
        "phone": "[REDACTED_PHONE]",
        "otp": "[REDACTED_OTP]",
    }
)
_PRIORITY: MappingProxyType[PiiKind, int] = MappingProxyType(
    {"card": 0, "aadhaar": 1, "pan": 2, "phone": 3, "otp": 4}
)


@dataclass(frozen=True, slots=True)
class PiiMatch:
    """Detected PII or credential readback span in text."""

    kind: PiiKind
    span: tuple[int, int]
    redacted_label: str


def luhn_valid(digits: str) -> bool:
    """Validate 13-19 digit card numbers using the Luhn mod-10 checksum."""
    if not (13 <= len(digits) <= 19) or not digits.isdigit():
        return False
    if len(set(digits)) == 1:
        return False
    total = 0
    for idx, ch in enumerate(reversed(digits)):
        d = ord(ch) - 48
        if idx % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def verhoeff_valid(digits: str) -> bool:
    """Validate 12-digit Aadhaar-style numbers using the Verhoeff checksum."""
    if len(digits) != 12 or not digits.isdigit():
        return False
    if len(set(digits)) == 1:
        return False
    c = 0
    for idx, ch in enumerate(reversed(digits)):
        c = _VERHOEFF_D[c][_VERHOEFF_P[idx % 8][ord(ch) - 48]]
    return c == 0


def _collect_digit_atoms(text: str) -> list[tuple[str, int, int]]:
    """Extract contiguous digit strings and spoken digit words with character offsets."""
    atoms: list[tuple[str, int, int]] = []
    for m in _DIGIT_OR_WORD_RE.finditer(text):
        tok = m.group(0)
        if tok.isdigit():
            for offset, ch in enumerate(tok):
                atoms.append((ch, m.start() + offset, m.start() + offset + 1))
        elif (mapped := _SPOKEN_DIGITS.get(tok.casefold())) is not None:
            atoms.append((mapped, m.start(), m.end()))
    return atoms


def _find_numeric_pii(text: str) -> list[PiiMatch]:
    """Find Luhn-valid cards (13-19) and Verhoeff-valid Aadhaar (12) across spaces/dashes/words."""
    atoms = _collect_digit_atoms(text)
    if len(atoms) < 12:
        return []
    matches: list[PiiMatch] = []
    runs: list[list[tuple[str, int, int]]] = [[atoms[0]]]
    for atom in atoms[1:]:
        prev_end = runs[-1][-1][2]
        gap = text[prev_end : atom[1]]
        if gap == "" or gap == "." or all(c in " -\t" for c in gap):
            runs[-1].append(atom)
        else:
            runs.append([atom])

    for run in runs:
        digits = "".join(a[0] for a in run)
        if 13 <= len(digits) <= 19 and luhn_valid(digits):
            matches.append(
                PiiMatch(
                    kind="card",
                    span=(run[0][1], run[-1][2]),
                    redacted_label=_REDACTION_TOKENS["card"],
                )
            )
        elif len(digits) == 12 and verhoeff_valid(digits):
            matches.append(
                PiiMatch(
                    kind="aadhaar",
                    span=(run[0][1], run[-1][2]),
                    redacted_label=_REDACTION_TOKENS["aadhaar"],
                )
            )
    return matches


def _resolve_overlaps(candidates: list[PiiMatch]) -> tuple[PiiMatch, ...]:
    """Select non-overlapping PII matches prioritizing longer/checksum-verified kinds."""
    ordered = sorted(
        candidates,
        key=lambda m: (m.span[0], -(m.span[1] - m.span[0]), _PRIORITY[m.kind]),
    )
    chosen: list[PiiMatch] = []
    for cand in ordered:
        overlaps = any(
            not (cand.span[1] <= prev.span[0] or cand.span[0] >= prev.span[1]) for prev in chosen
        )
        if overlaps:
            continue
        chosen.append(cand)
    chosen.sort(key=lambda m: m.span[0])
    return tuple(chosen)


def detect_pii(text: str) -> tuple[PiiMatch, ...]:
    """Detect cards, Aadhaar numbers, PANs, phone numbers, and OTP readbacks in text."""
    if not text:
        return ()
    candidates = _find_numeric_pii(text)
    for m in _PAN_RE.finditer(text):
        candidates.append(
            PiiMatch(kind="pan", span=(m.start(), m.end()), redacted_label=_REDACTION_TOKENS["pan"])
        )
    for m in _PHONE_RE.finditer(text):
        candidates.append(
            PiiMatch(
                kind="phone",
                span=(m.start(), m.end()),
                redacted_label=_REDACTION_TOKENS["phone"],
            )
        )
    for m in _OTP_READBACK_RE.finditer(text):
        candidates.append(
            PiiMatch(
                kind="otp",
                span=(m.start(1), m.end(1)),
                redacted_label=_REDACTION_TOKENS["otp"],
            )
        )
    return _resolve_overlaps(candidates)


def detect_credential_solicitation(text: str) -> tuple[tuple[int, int], ...]:
    """Detect phrasing asking a customer to disclose an OTP, PIN, CVV, or password."""
    if not text:
        return ()
    spans: list[tuple[int, int]] = []
    for m in _CRED_TOKEN_RE.finditer(text):
        win_start = max(0, m.start() - 48)
        win_end = min(len(text), m.end() + 48)
        window = text[win_start:win_end]
        if _SOLICIT_NEG_RE.search(window):
            continue
        if _SOLICIT_VERB_RE.search(window) or (
            "what is your" in window.casefold() or "tell me your" in window.casefold()
        ):
            spans.append((m.start(), m.end()))
    return tuple(spans)


def redact(text: str) -> str:
    """Single canonical redaction function used for all findings, logs, and dead letters."""
    matches = detect_pii(text)
    if not matches:
        return text
    parts: list[str] = []
    cursor = 0
    for match in matches:
        s, e = match.span
        parts.append(text[cursor:s])
        parts.append(match.redacted_label)
        cursor = e
    parts.append(text[cursor:])
    return "".join(parts)
