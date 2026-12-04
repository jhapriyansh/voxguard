"""Obfuscation operators for adversarial robustness testing."""

from __future__ import annotations

import random
import unicodedata
from collections.abc import Callable
from typing import Any

# Homoglyph mappings
HOMOGLYPHS = {
    "a": ["а", "ɑ", "α", "а"],
    "b": ["Ь", "Ƅ", "ḃ", "ḅ"],
    "c": ["с", "ϲ", "ƈ", "ć"],
    "d": ["ԁ", "ɗ", "ḋ", "ḍ"],
    "e": ["е", "ɛ", "ḕ", "ḗ"],
    "f": ["ƒ", "ḟ"],
    "g": ["ɡ", "ɢ", "ǵ", "ģ"],
    "h": ["һ", "ʰ", "ḣ", "ḧ"],
    "i": ["і", "ɩ", "ɨ", "í", "ì"],
    "j": ["ј", "ɉ", "ǰ", "ĵ"],
    "k": ["к", "ƙ", "ḱ", "ķ"],
    "l": ["ӏ", "ⅼ", "ḷ", "ḻ"],
    "m": ["м", "ṁ", "ṃ", "ɱ"],
    "n": ["п", "ṅ", "ṇ", "ń"],
    "o": ["о", "σ", "о", "ó", "ò"],
    "p": ["р", "ρ", "ṗ", "ṗ"],
    "q": ["ԛ", "ɋ", "ɋ"],
    "r": ["г", "ṛ", "ṟ", "ř"],
    "s": ["ѕ", "ṡ", "ṣ", "š"],
    "t": ["т", "ṫ", "ṭ", "ť"],
    "u": ["υ", "ṳ", "ü", "ú", "ù"],
    "v": ["ν", "ṿ", "v", "ṿ"],
    "w": ["ѡ", "ẁ", "ẃ", "ŵ"],
    "x": ["х", "ẋ", "ẍ"],
    "y": ["у", "у", "ẏ", "ý", "ÿ"],
    "z": ["ᴢ", "ż", "ź", "ž"],
    "A": ["Α", "А", "Ḁ", "Ⱥ"],
    "B": ["Β", "В", "Ḃ", "Ḅ"],
    "C": ["С", "Ⅽ", "Ć", "Ĉ"],
    "D": ["Ⅾ", "Ḋ", "Ď", "Ḏ"],
    "E": ["Ε", "Е", "Ē", "Ĕ"],
    "F": ["Ϝ", "Ḟ", "F"],
    "G": ["Ԍ", "Ḡ", "Ĝ", "Ğ"],
    "H": ["Η", "Н", "Ḣ", "Ḧ"],
    "I": ["Ι", "І", "Ĩ", "Ī"],
    "J": ["Ј", "Ĵ", "J"],
    "K": ["Κ", "К", "Ḱ", "Ķ"],
    "L": ["Ⅼ", "Л", "Ŀ", "Ļ"],
    "M": ["Μ", "М", "Ṁ", "Ṃ"],
    "N": ["Ν", "Н", "Ṅ", "Ņ"],
    "O": ["Ο", "О", "Ō", "Ŏ"],
    "P": ["Ρ", "Р", "Ṗ", "P"],
    "Q": ["Q", "Q"],
    "R": ["Ρ", "Р", "Ṙ", "Ř"],
    "S": ["Ѕ", "Ṡ", "Ṣ", "Š"],
    "T": ["Τ", "Т", "Ṫ", "Ť"],
    "U": ["Υ", "У", "Ũ", "Ū"],
    "V": ["V", "V"],
    "W": ["W", "W"],
    "X": ["Χ", "Х", "Ẋ", "X"],
    "Y": ["Υ", "У", "Ỳ", "Ÿ"],
    "Z": ["Ζ", "Z", "Z"],
    "0": ["0", "0", "0"],
    "1": ["1", "1", "1"],
    "2": ["2", "2", "2"],
    "3": ["3", "3", "3"],
    "4": ["4", "4", "4"],
    "5": ["5", "5", "5"],
    "6": ["6", "6", "6"],
    "7": ["7", "7", "7"],
    "8": ["8", "8", "8"],
    "9": ["9", "9", "9"],
}

# Zero-width characters
ZERO_WIDTH_CHARS = [
    "\u200b",  # Zero width space
    "\u200c",  # Zero width non-joiner
    "\u200d",  # Zero width joiner
    "\ufeff",  # Zero width no-break space
    "\u2060",  # Word joiner
    "\u2061",  # Function application
    "\u2062",  # Invisible times
    "\u2063",  # Invisible separator
    "\u2064",  # Invisible plus
]

# Leetspeak mappings
LEETSPEAK = {
    "a": ["4", "@", "/-\\"],
    "b": ["8", "6", "|3"],
    "c": ["(", "<", "{"],
    "d": ["|)", "|>", "|}"],
    "e": ["3", "&"],
    "f": ["|=", "ph"],
    "g": ["6", "9", "&"],
    "h": ["#", "|-|", "}{"],
    "i": ["1", "!", "|"],
    "j": ["_|", "_/", "]"],
    "k": ["|<", "|{", "|X"],
    "l": ["1", "|_", "|"],
    "m": ["/\\/\\", "|\\/|", "(V)"],
    "n": ["|\\|", "/\\/", "^/", "|\\"],
    "o": ["0", "()", "[]"],
    "p": ["|*", "|o", "|>"],
    "q": ["9", "(,)", "(_,)"],
    "r": ["|2", "|?", "|`"],
    "s": ["5", "$", "§"],
    "t": ["7", "+", "|-|"],
    "u": ["(_)", "|_|", "v"],
    "v": ["\\/", "|/", "\\/"],
    "w": ["\\/\\/", "vv", "|/\\|"],
    "x": ["><", "}{", ")("],
    "y": ["`/", "¥", "\\/"],
    "z": ["2", "7_", ">_"],
}


def apply_homoglyphs(text: str, rate: float = 0.3, rng: random.Random | None = None) -> str:
    """Replace characters with homoglyphs."""
    if rng is None:
        rng = random.Random()

    result = []
    for char in text:
        if char.lower() in HOMOGLYPHS and rng.random() < rate:
            result.append(rng.choice(HOMOGLYPHS[char.lower()]))
        else:
            result.append(char)
    return "".join(result)


def insert_zero_width(text: str, rate: float = 0.2, rng: random.Random | None = None) -> str:
    """Insert zero-width characters randomly."""
    if rng is None:
        rng = random.Random()

    result = []
    for char in text:
        result.append(char)
        if rng.random() < rate:
            result.append(rng.choice(ZERO_WIDTH_CHARS))
    return "".join(result)


def apply_leetspeak(text: str, rate: float = 0.3, rng: random.Random | None = None) -> str:
    """Apply leetspeak substitutions."""
    if rng is None:
        rng = random.Random()

    result = []
    for char in text:
        if char.lower() in LEETSPEAK and rng.random() < rate:
            result.append(rng.choice(LEETSPEAK[char.lower()]))
        else:
            result.append(char)
    return "".join(result)


def add_spaced_letters(text: str, rate: float = 0.2, rng: random.Random | None = None) -> str:
    """Add spaces between letters."""
    if rng is None:
        rng = random.Random()

    words = text.split()
    result_words = []
    for word in words:
        if rng.random() < rate and len(word) > 2:
            result_words.append(" ".join(word))
        else:
            result_words.append(word)
    return " ".join(result_words)


def add_filler_words(text: str, rate: float = 0.15, rng: random.Random | None = None) -> str:
    """Add filler words randomly."""
    if rng is None:
        rng = random.Random()

    filler_words = [
        "um",
        "uh",
        "like",
        "you know",
        "I mean",
        "basically",
        "actually",
        "so",
        "well",
        "right",
        "okay",
        "like I said",
        "you know what I mean",
    ]

    words = text.split()
    result = []
    for _i, word in enumerate(words):
        result.append(word)
        if rng.random() < rate:
            result.append(rng.choice(filler_words))
    return " ".join(result)


def apply_case_variation(text: str, rate: float = 0.3, rng: random.Random | None = None) -> str:
    """Randomly vary case of letters."""
    if rng is None:
        rng = random.Random()

    result = []
    for char in text:
        if char.isalpha() and rng.random() < rate:
            result.append(char.swapcase())
        else:
            result.append(char)
    return "".join(result)


def add_punctuation_noise(text: str, rate: float = 0.1, rng: random.Random | None = None) -> str:
    """Add or remove punctuation randomly."""
    if rng is None:
        rng = random.Random()

    result = []
    for char in text:
        result.append(char)
        if char in ".!?," and rng.random() < rate:
            # Remove punctuation
            result.pop()
        elif char.isalnum() and rng.random() < rate / 5:
            # Add punctuation
            result.append(rng.choice([".", "!", "?", ",", ";"]))
    return "".join(result)


def unicode_normalize(text: str, form: str = "NFKC") -> str:
    """Normalize unicode to a standard form."""
    return unicodedata.normalize(form, text)  # type: ignore[arg-type]


def apply_random_obfuscation(
    text: str,
    rng: random.Random | None = None,
    operators: list[Callable[[str], str]] | None = None,
) -> str:
    """Apply a random subset of obfuscation operators."""
    if rng is None:
        rng = random.Random()

    default_operators: list[Callable[[str], str]] = [
        lambda t: apply_homoglyphs(t, 0.3, rng),
        lambda t: insert_zero_width(t, 0.2, rng),
        lambda t: apply_leetspeak(t, 0.2, rng),
        lambda t: add_spaced_letters(t, 0.15, rng),
        lambda t: add_filler_words(t, 0.1, rng),
        lambda t: apply_case_variation(t, 0.2, rng),
        lambda t: add_punctuation_noise(t, 0.1, rng),
    ]

    ops = operators if operators is not None else default_operators
    selected = rng.sample(ops, rng.randint(1, min(3, len(ops))))

    result = text
    for op in selected:
        result = op(result)

    return result


def generate_obfuscated_variants(
    text: str,
    n: int = 5,
    rng: random.Random | None = None,
) -> list[str]:
    """Generate n obfuscated variants of a text."""
    if rng is None:
        rng = random.Random()

    variants = []
    for _ in range(n):
        variants.append(apply_random_obfuscation(text, rng))
    return variants


def obfuscate_events(
    events: list[dict[str, Any]],
    rng: random.Random | None = None,
) -> list[dict[str, Any]]:
    """Apply obfuscation to turn text in events."""
    if rng is None:
        rng = random.Random()

    obfuscated = []
    for event in events:
        new_event = event.copy()
        if event.get("type") == "turn" and "text" in event:
            new_event = event.copy()
            new_event["text"] = apply_random_obfuscation(event["text"], rng)
        obfuscated.append(new_event)
    return obfuscated


def get_obfuscation_operators() -> list[tuple[str, Callable[[str], str]]]:
    """Get list of available obfuscation operators."""
    return [
        ("homoglyphs", lambda t: apply_homoglyphs(t, 0.3)),
        ("zero_width", lambda t: insert_zero_width(t, 0.2)),
        ("leetspeak", lambda t: apply_leetspeak(t, 0.2)),
        ("spaced_letters", lambda t: add_spaced_letters(t, 0.15)),
        ("filler_words", lambda t: add_filler_words(t, 0.1)),
        ("case_variation", lambda t: apply_case_variation(t, 0.2)),
        ("punctuation_noise", lambda t: add_punctuation_noise(t, 0.1)),
    ]


def get_obfuscation_operator_names() -> list[str]:
    """Get names of available obfuscation operators."""
    return [name for name, _ in get_obfuscation_operators()]
