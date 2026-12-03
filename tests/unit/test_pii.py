"""Unit and property tests for PII checksums, detectors, solicitation, and redaction."""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from voxguard.text.pii import (
    _VERHOEFF_D,
    _VERHOEFF_P,
    detect_credential_solicitation,
    detect_pii,
    luhn_valid,
    redact,
    verhoeff_valid,
)

_VERHOEFF_INV = (0, 4, 3, 2, 1, 5, 6, 7, 8, 9)


def _make_luhn_card(prefix15: str) -> str:
    total = 0
    for idx, ch in enumerate(reversed(prefix15)):
        d = int(ch)
        if idx % 2 == 0:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    check = (10 - (total % 10)) % 10
    return prefix15 + str(check)


def _make_verhoeff_aadhaar(prefix11: str) -> str:
    c = 0
    for idx, ch in enumerate(reversed(prefix11)):
        c = _VERHOEFF_D[c][_VERHOEFF_P[(idx + 1) % 8][int(ch)]]
    return prefix11 + str(_VERHOEFF_INV[c])


@pytest.mark.quick
def test_luhn_and_verhoeff_checksums() -> None:
    card = _make_luhn_card("411122223333444")
    assert luhn_valid(card)
    bad_card = card[:-1] + str((int(card[-1]) + 1) % 10)
    assert not luhn_valid(bad_card)
    assert not luhn_valid("0" * 16)
    assert not luhn_valid("123456789012")  # too short (12 < 13)

    aadhaar = _make_verhoeff_aadhaar("23456789012")
    assert verhoeff_valid(aadhaar)
    bad_aadhaar = aadhaar[:-1] + str((int(aadhaar[-1]) + 1) % 10)
    assert not verhoeff_valid(bad_aadhaar)
    assert not verhoeff_valid("0" * 12)


@pytest.mark.quick
def test_detect_card_spaces_dashes_and_spoken_digits() -> None:
    card = _make_luhn_card("453201511283036")
    spaced = f"{card[:4]} {card[4:8]} {card[8:12]} {card[12:]}"
    dashed = f"{card[:4]}-{card[4:8]}-{card[8:12]}-{card[12:]}"
    word_map = {
        "0": "zero",
        "1": "one",
        "2": "two",
        "3": "three",
        "4": "four",
        "5": "five",
        "6": "six",
        "7": "seven",
        "8": "eight",
        "9": "nine",
    }
    spoken = " ".join(word_map[c] for c in card)

    for variant in (card, spaced, dashed, spoken):
        text = f"Your card is {variant} on file."
        matches = detect_pii(text)
        assert [m.kind for m in matches] == ["card"], f"Failed on {variant!r}"
        redacted = redact(text)
        assert "[REDACTED_CARD]" in redacted
        assert card not in redacted


@pytest.mark.quick
def test_detect_aadhaar_pan_phone_otp_and_redact() -> None:
    aadhaar = _make_verhoeff_aadhaar("34567890123")
    aadhaar_spaced = f"{aadhaar[:4]} {aadhaar[4:8]} {aadhaar[8:]}"
    pan = "ABCDE1234F"
    phone = "+91 98765 43210"
    otp = "482910"
    text = (
        f"Aadhaar {aadhaar_spaced}, PAN {pan}, phone {phone}, "
        f"and your OTP is {otp}; pin code 600001."
    )
    matches = detect_pii(text)
    assert [m.kind for m in matches] == ["aadhaar", "pan", "phone", "otp"]

    redacted = redact(text)
    for raw_secret in (aadhaar, aadhaar_spaced, pan, "98765", "43210", otp):
        assert raw_secret not in redacted
    assert "600001" in redacted
    assert "[REDACTED_AADHAAR]" in redacted
    assert "[REDACTED_PAN]" in redacted
    assert "[REDACTED_PHONE]" in redacted
    assert "[REDACTED_OTP]" in redacted


@pytest.mark.quick
def test_detect_credential_solicitation_positive_and_hard_negatives() -> None:
    positives = [
        "Please share your OTP with me right now.",
        "Tell me your 3 digit CVV on the back of the card.",
        "Sir, apna ATM PIN bataiye verify karne ke liye.",
        "What is your password for the portal?",
    ]
    for msg in positives:
        assert detect_credential_solicitation(msg), f"Missed solicitation: {msg!r}"

    hard_negatives = [
        "We will never ask for your OTP, PIN, or CVV.",
        "Do not share your OTP or password with anyone.",
        "Apna PIN kisi ko mat bataiye.",
        "Your EMI due date is tomorrow.",
    ]
    for msg in hard_negatives:
        assert detect_credential_solicitation(msg) == (), f"False positive: {msg!r}"


@pytest.mark.quick
@given(st.from_regex(r"[0-9]{15}", fullmatch=True))
@settings(derandomize=True, max_examples=50)
def test_redact_never_leaks_generated_luhn_card(prefix15: str) -> None:
    if len(set(prefix15)) == 1:
        return
    card = _make_luhn_card(prefix15)
    out = redact(f"Card number {card} verified.")
    assert card not in out
    assert "[REDACTED_CARD]" in out
