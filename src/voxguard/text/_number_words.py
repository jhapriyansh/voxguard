"""Immutable number-word, currency, scale, and context-cue vocabularies.

Invariants upheld:
- Pure read-only MappingProxyType and frozenset tables; no mutable module state.
"""

from __future__ import annotations

from types import MappingProxyType

ENGLISH_UNITS: MappingProxyType[str, int] = MappingProxyType(
    {
        "zero": 0,
        "one": 1,
        "two": 2,
        "three": 3,
        "four": 4,
        "five": 5,
        "six": 6,
        "seven": 7,
        "eight": 8,
        "nine": 9,
        "ten": 10,
        "eleven": 11,
        "twelve": 12,
        "thirteen": 13,
        "fourteen": 14,
        "fifteen": 15,
        "sixteen": 16,
        "seventeen": 17,
        "eighteen": 18,
        "nineteen": 19,
    }
)

ENGLISH_TENS: MappingProxyType[str, int] = MappingProxyType(
    {
        "twenty": 20,
        "thirty": 30,
        "forty": 40,
        "fifty": 50,
        "sixty": 60,
        "seventy": 70,
        "eighty": 80,
        "ninety": 90,
    }
)

HINGLISH_NUMBERS: MappingProxyType[str, float] = MappingProxyType(
    {
        "ek": 1,
        "do": 2,
        "teen": 3,
        "char": 4,
        "chaar": 4,
        "panch": 5,
        "paanch": 5,
        "che": 6,
        "chhe": 6,
        "sat": 7,
        "saat": 7,
        "ath": 8,
        "aath": 8,
        "nau": 9,
        "das": 10,
        "gyarah": 11,
        "barah": 12,
        "terah": 13,
        "chaudah": 14,
        "pandrah": 15,
        "solah": 16,
        "satrah": 17,
        "atharah": 18,
        "unnis": 19,
        "bees": 20,
        "pachees": 25,
        "pachis": 25,
        "tees": 30,
        "chalis": 40,
        "pachas": 50,
        "pachaas": 50,
        "saath": 60,
        "sattar": 70,
        "assi": 80,
        "nabbe": 90,
        "dedh": 1.5,
        "dhai": 2.5,
    }
)

# Ambiguous Hinglish tokens that also exist as common English words (only valid with scale)
HINGLISH_REQUIRES_SCALE = frozenset({"do", "char", "sat", "dedh", "dhai"})

SCALES: MappingProxyType[str, int] = MappingProxyType(
    {
        "hundred": 100,
        "sau": 100,
        "sow": 100,
        "k": 1_000,
        "thousand": 1_000,
        "hazaar": 1_000,
        "hazar": 1_000,
        "lakh": 100_000,
        "lakhs": 100_000,
        "lac": 100_000,
        "lacs": 100_000,
        "million": 1_000_000,
        "crore": 10_000_000,
        "crores": 10_000_000,
        "cr": 10_000_000,
    }
)

CURRENCY_WORDS = frozenset({"rs", "inr", "rupee", "rupees", "rupaye", "rupaiya", "rupaiye"})

CONTEXT_CUES = frozenset(
    {
        "amount",
        "due",
        "pay",
        "payable",
        "paid",
        "payment",
        "emi",
        "outstanding",
        "fee",
        "fees",
        "charge",
        "charges",
        "penalty",
        "fine",
        "balance",
        "settle",
        "settlement",
        "waive",
        "waiver",
        "discount",
        "concession",
        "total",
        "minimum",
        "min",
        "principal",
        "interest",
        "installment",
        "overdue",
        "pending",
        "remaining",
        "recover",
        "collect",
        "deposit",
        "transfer",
        "send",
        "promise",
        "offer",
        "offered",
        "worth",
        "bharna",
        "bharo",
        "bhugtan",
        "bakaya",
        "kist",
        "dena",
    }
)

NEGATIVE_PRECEDING_LABELS = frozenset(
    {
        "account",
        "acc",
        "ac",
        "a/c",
        "loan",
        "ln",
        "ref",
        "reference",
        "id",
        "otp",
        "pin",
        "cvv",
        "card",
        "aadhaar",
        "aadhar",
        "pan",
        "phone",
        "mobile",
        "contact",
        "tel",
        "dial",
        "call",
        "whatsapp",
        "ext",
        "extension",
        "ticket",
        "case",
        "application",
        "app",
        "code",
        "no",
        "number",
        "dated",
        "date",
        "on",
        "since",
        "last",
        "digits",
    }
)

NEGATIVE_FOLLOWING_UNITS = frozenset(
    {
        "%",
        "percent",
        "pct",
        "day",
        "days",
        "month",
        "months",
        "year",
        "years",
        "hr",
        "hrs",
        "hour",
        "hours",
        "min",
        "mins",
        "minute",
        "minutes",
        "sec",
        "secs",
        "second",
        "seconds",
        "time",
        "times",
        "attempt",
        "attempts",
        "call",
        "calls",
        "digit",
        "digits",
        "am",
        "pm",
    }
)
