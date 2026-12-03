"""Exhaustive unit and property tests for monetary amount extraction."""

from __future__ import annotations

import time

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from voxguard.text.numbers import extract_amounts

_ONES = [
    "",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
]
_TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventhy", "eighty", "ninety"]
_TENS[7] = "seventy"


def _under_thousand_words(n: int) -> str:
    parts: list[str] = []
    if n >= 100:
        parts.append(f"{_ONES[n // 100]} hundred")
        n %= 100
    if n >= 20:
        t = _TENS[n // 10]
        o = _ONES[n % 10]
        parts.append(f"{t} {o}".strip())
    elif n > 0:
        parts.append(_ONES[n])
    return " ".join(parts)


def _int_to_indian_english(n: int) -> str:
    if n == 0:
        return "zero"
    parts: list[str] = []
    if n >= 10_000_000:
        parts.append(f"{_under_thousand_words(n // 10_000_000)} crore")
        n %= 10_000_000
    if n >= 100_000:
        parts.append(f"{_under_thousand_words(n // 100_000)} lakh")
        n %= 100_000
    if n >= 1_000:
        parts.append(f"{_under_thousand_words(n // 1_000)} thousand")
        n %= 1_000
    if n > 0:
        parts.append(_under_thousand_words(n))
    return " ".join(parts)


def _format_indian(n: int) -> str:
    s = str(n)
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    groups: list[str] = []
    while len(head) > 2:
        groups.append(head[-2:])
        head = head[:-2]
    if head:
        groups.append(head)
    groups.reverse()
    return ",".join(groups) + "," + tail


@pytest.mark.quick
def test_extract_currency_and_separators() -> None:
    text = "Pay ₹12,500 or Rs. 1,25,000/- or INR 2500.50 or 500 rupees or 750 rupaye."
    got = extract_amounts(text)
    assert [m.value for m in got] == [12500.0, 125000.0, 2500.5, 500.0, 750.0]
    for m in got:
        assert text[m.span[0] : m.span[1]] == m.raw
        assert m.has_currency


@pytest.mark.quick
def test_extract_suffixes_mixed_and_hinglish() -> None:
    cases = [
        ("Your EMI due is 12.5k today.", [12500.0]),
        ("Settle for Rs. 1.5 lakh or 2cr.", [150000.0, 20000000.0]),
        ("Total payable is twelve thousand five hundred.", [12500.0]),
        ("Minimum due is 12 thousand 500.", [12500.0]),
        ("Aapka bakaya paanch hazaar do sau rupaye hai.", [5200.0]),
        ("Please pay 1 lakh 25 thousand 4 hundred and fifty.", [125450.0]),
        ("Pay do hazaar rupaye or dedh lakh.", [2000.0, 150000.0]),
        ("Waiver of a thousand rupees offered.", [1000.0]),
    ]
    for text, expected in cases:
        got = [m.value for m in extract_amounts(text)]
        assert got == expected, f"Failed on {text!r}: got {got}"


@pytest.mark.quick
def test_extract_context_cue_vs_bare_numbers() -> None:
    got_cues = [m.value for m in extract_amounts("Your EMI is 4500 and late fee 250.")]
    assert got_cues == [4500.0, 250.0]
    assert extract_amounts("I called 3 times and waited 15 minutes in room 204.") == ()
    assert extract_amounts("Please do pay this in one call or two steps.") == ()
    # Separate amounts connected by 'and' must not merge
    got = [m.value for m in extract_amounts("Pay five thousand and seven thousand rupees.")]
    assert got == [5000.0, 7000.0]
    got2 = [m.value for m in extract_amounts("Pay Rs. 5,000 and Rs. 7,000.")]
    assert got2 == [5000.0, 7000.0]


@pytest.mark.quick
def test_exclude_dates_phones_percentages_and_loan_ids() -> None:
    non_amounts = [
        "Due date is 15/05/2026 or 2026-12-03 or May 15, 2026.",
        "Your installment is due on 15 May and next on 5th June.",
        "Call +91 9876543210 or 98765-43210 or 044-22334455.",
        "Interest rate is 18.5% or 12 percent or 14 per cent.",
        "Your loan LN-123456 and account number 456789012345 and OTP 482910.",
        "Your loan 998877 has overdue EMI.",
        "Pay within 5 days or 24 hours at 7 pm.",
    ]
    for text in non_amounts:
        assert extract_amounts(text) == (), f"False positive in {text!r}"

    mixed = "Your loan 123456 has EMI due of 5,000 at 18% on 15/05/2026; call 9876543210."
    assert [m.value for m in extract_amounts(mixed)] == [5000.0]


@pytest.mark.quick
def test_extract_amounts_linear_time() -> None:
    text = "Pay ₹500 and " * 2000 + "due 1200."
    t0 = time.perf_counter()
    got = extract_amounts(text)
    assert time.perf_counter() - t0 < 0.5
    assert len(got) == 2001


@pytest.mark.quick
@given(st.integers(min_value=100, max_value=99_999_999))
@settings(derandomize=True, max_examples=100)
def test_extract_amounts_round_trip_property(amount: int) -> None:
    forms = [
        f"Your EMI due is ₹{amount:,}.",
        f"Please pay Rs. {_format_indian(amount)}/- today.",
        f"The total payable amount is {_int_to_indian_english(amount)} rupees.",
    ]
    for text in forms:
        mentions = extract_amounts(text)
        assert [m.value for m in mentions] == [float(amount)], f"Failed on {text!r}"
        s, e = mentions[0].span
        assert text[s:e] == mentions[0].raw
