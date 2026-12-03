"""Deterministic, linear-time text normalization with character offset maps.

Invariants upheld:
- INV-13: Case, spacing, punctuation, zero-width, and homoglyph obfuscation normalize identically.
- INV-15: Single-pass / linear-time O(N) processing with no backtracking regexes.
- Idempotence: normalize_text(normalize_text(s).text).text == normalize_text(s).text.
- Offset soundness: Every normalized span maps back to a valid slice in original text.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass

from voxguard.text._homoglyphs import HOMOGLYPH_MAP, LEET_MAP, PUNCT_MAP

_JOIN_SEPS = frozenset(" .-_*\t\n\r")
_COLLAPSE_PUNCT = frozenset(".,!?;:-_*~")
_UNIT_SYMBOLS = frozenset("@$!")
_LEET_CHARS = frozenset(LEET_MAP)
_PROTECTED_PREFIX_SUFFIXES = frozenset(
    {
        "k",
        "rs",
        "inr",
        "lac",
        "lakh",
        "cr",
        "crore",
        "am",
        "pm",
        "st",
        "nd",
        "rd",
        "th",
        "hr",
        "hrs",
        "min",
        "sec",
    }
)


@dataclass(frozen=True, slots=True)
class NormalizedText:
    """Normalized text paired with per-character spans in the original string."""

    original: str
    text: str
    char_spans: tuple[tuple[int, int], ...]

    def map_span(self, start: int, end: int) -> tuple[int, int]:
        """Map a half-open span [start, end) in normalized text to original text."""
        if start < 0 or end < start or end > len(self.text):
            msg = f"Invalid normalized span [{start}, {end}) for length {len(self.text)}"
            raise ValueError(msg)
        if not self.text:
            return (0, 0)
        if start == end:
            pos = self.char_spans[-1][1] if start == len(self.text) else self.char_spans[start][0]
            return (pos, pos)
        orig_start = min(s for s, _ in self.char_spans[start:end])
        orig_end = max(e for _, e in self.char_spans[start:end])
        return (orig_start, orig_end)


def _strip_cf_and_cluster_nfkc(text: str) -> tuple[list[str], list[tuple[int, int]]]:
    """Strip format controls (Cf) and apply NFKC per combining cluster with exact spans."""
    raw_chars: list[str] = []
    raw_spans: list[tuple[int, int]] = []
    for idx, ch in enumerate(text):
        if unicodedata.category(ch) == "Cf":
            continue
        raw_chars.append(ch)
        raw_spans.append((idx, idx + 1))

    chars: list[str] = []
    spans: list[tuple[int, int]] = []
    n = len(raw_chars)
    i = 0
    while i < n:
        j = i + 1
        while j < n and (
            unicodedata.combining(raw_chars[j]) != 0 or 0x1160 <= ord(raw_chars[j]) <= 0x11FF
        ):
            j += 1
        cluster = "".join(raw_chars[i:j])
        nfkc = unicodedata.normalize("NFKC", cluster)
        cluster_span = (raw_spans[i][0], raw_spans[j - 1][1])
        for out_ch in nfkc:
            if unicodedata.category(out_ch) != "Cf":
                chars.append(out_ch)
                spans.append(cluster_span)
        i = j
    return chars, spans


def _fold_case_homoglyphs_punct(
    chars: list[str],
    spans: list[tuple[int, int]],
) -> tuple[list[str], list[tuple[int, int]]]:
    """Fold fancy punctuation, homoglyphs, and Unicode case."""
    out_chars: list[str] = []
    out_spans: list[tuple[int, int]] = []
    for ch, sp in zip(chars, spans, strict=True):
        mapped = PUNCT_MAP.get(ch, ch)
        mapped = HOMOGLYPH_MAP.get(mapped, mapped)
        for cf_ch in mapped.casefold():
            final_ch = HOMOGLYPH_MAP.get(cf_ch, cf_ch)
            out_chars.append(final_ch)
            out_spans.append(sp)
    return out_chars, out_spans


def _collapse_whitespace_and_punct(
    chars: list[str],
    spans: list[tuple[int, int]],
) -> tuple[list[str], list[tuple[int, int]]]:
    """Collapse whitespace runs to single spaces, strip edges, collapse repeated punct."""
    out_chars: list[str] = []
    out_spans: list[tuple[int, int]] = []
    n = len(chars)
    i = 0
    while i < n:
        ch = chars[i]
        if ch.isspace():
            start_sp = spans[i][0]
            j = i + 1
            while j < n and chars[j].isspace():
                j += 1
            end_sp = spans[j - 1][1]
            if out_chars:
                out_chars.append(" ")
                out_spans.append((start_sp, end_sp))
            i = j
            continue
        if ch in _COLLAPSE_PUNCT:
            start_sp = spans[i][0]
            j = i + 1
            while j < n and chars[j] == ch:
                j += 1
            out_chars.append(ch)
            out_spans.append((start_sp, spans[j - 1][1]))
            i = j
            continue
        out_chars.append(ch)
        out_spans.append(spans[i])
        i += 1
    if out_chars and out_chars[-1] == " ":
        out_chars.pop()
        out_spans.pop()
    return out_chars, out_spans


def _is_unit_char(ch: str) -> bool:
    return ch.isascii() and (ch.isalpha() or ch in _UNIT_SYMBOLS or ch.isdigit())


def _is_ascii_alnum(ch: str) -> bool:
    return ch.isascii() and ch.isalnum()


def _collect_spaced_units(
    chars: list[str],
    spans: list[tuple[int, int]],
    start: int,
) -> tuple[list[tuple[str, tuple[int, int]]], int]:
    """Collect a maximal run of single-character tokens separated by spaces/punctuation."""
    n = len(chars)
    units: list[tuple[str, tuple[int, int]]] = [(chars[start], spans[start])]
    cursor = start + 1
    last_unit_end = cursor
    while cursor < n:
        sep_start = cursor
        while cursor < n and chars[cursor] in _JOIN_SEPS:
            cursor += 1
        if cursor == sep_start or cursor >= n or not _is_unit_char(chars[cursor]):
            break
        if cursor + 1 < n and _is_ascii_alnum(chars[cursor + 1]):
            break
        units.append((chars[cursor], spans[cursor]))
        cursor += 1
        last_unit_end = cursor
    return units, last_unit_end


def _rejoin_spaced_letters(
    chars: list[str],
    spans: list[tuple[int, int]],
) -> tuple[list[str], list[tuple[int, int]]]:
    """Rejoin obfuscated spaced/punctuated single letters such as 'f u c k' or 'f.u.c.k'."""
    out_chars: list[str] = []
    out_spans: list[tuple[int, int]] = []
    n = len(chars)
    i = 0
    while i < n:
        ch = chars[i]
        prev_ok = i == 0 or not _is_ascii_alnum(chars[i - 1])
        next_ok = i + 1 == n or not _is_ascii_alnum(chars[i + 1])
        if prev_ok and next_ok and _is_unit_char(ch):
            units, end_idx = _collect_spaced_units(chars, spans, i)
            alpha_count = sum(1 for u, _ in units if u.isalpha())
            digit_count = sum(1 for u, _ in units if u.isdigit())
            should_merge = len(units) >= 3 and (
                alpha_count >= 3 or (alpha_count >= 2 and digit_count == 0)
            )
            if should_merge:
                for u_ch, u_sp in units:
                    out_chars.append(u_ch)
                    out_spans.append(u_sp)
                i = end_idx
                continue
        out_chars.append(ch)
        out_spans.append(spans[i])
        i += 1
    return out_chars, out_spans


def _should_fold_leetspeak(token: str) -> bool:
    """Return True if token is an alphabetic word with obfuscated digits/symbols."""
    has_alpha = any(c.isascii() and c.isalpha() for c in token)
    if not has_alpha:
        return False
    digit_run = 0
    for c in token:
        if c.isdigit():
            digit_run += 1
            if digit_run >= 3:
                return False
        else:
            digit_run = 0
    if token.startswith("rs") and len(token) > 2 and token[2:].isdigit():
        return False
    if token.startswith("inr") and len(token) > 3 and token[3:].isdigit():
        return False
    lead_digits = 0
    while lead_digits < len(token) and token[lead_digits].isdigit():
        lead_digits += 1
    return not (lead_digits > 0 and token[lead_digits:] in _PROTECTED_PREFIX_SUFFIXES)


def _fold_leetspeak(
    chars: list[str],
    spans: list[tuple[int, int]],
) -> tuple[list[str], list[tuple[int, int]]]:
    """Fold leetspeak digits/symbols inside alphabetic tokens without altering numbers."""
    out_chars = list(chars)
    n = len(chars)
    i = 0
    while i < n:
        if not (chars[i].isascii() and (chars[i].isalnum() or chars[i] in _UNIT_SYMBOLS)):
            i += 1
            continue
        j = i + 1
        while j < n and chars[j].isascii() and (chars[j].isalnum() or chars[j] in _UNIT_SYMBOLS):
            j += 1
        tok_end = j
        while tok_end > i and chars[tok_end - 1] == "!":
            tok_end -= 1
        token = "".join(chars[i:tok_end])
        if _should_fold_leetspeak(token):
            for k in range(i, tok_end):
                if chars[k] in _LEET_CHARS:
                    out_chars[k] = LEET_MAP[chars[k]]
        i = j
    return out_chars, spans


def _collapse_repeated_letters(
    chars: list[str],
    spans: list[tuple[int, int]],
) -> tuple[list[str], list[tuple[int, int]]]:
    """Collapse runs of identical ASCII letters beyond two characters."""
    out_chars: list[str] = []
    out_spans: list[tuple[int, int]] = []
    n = len(chars)
    i = 0
    while i < n:
        ch = chars[i]
        if ch.isascii() and ch.isalpha():
            j = i + 1
            while j < n and chars[j] == ch:
                j += 1
            out_chars.append(ch)
            out_spans.append(spans[i])
            if j - i >= 2:
                out_chars.append(ch)
                out_spans.append((spans[i + 1][0], spans[j - 1][1]))
            i = j
        else:
            out_chars.append(ch)
            out_spans.append(spans[i])
            i += 1
    return out_chars, out_spans


def normalize_text(text: str) -> NormalizedText:
    """Normalize turn text deterministically while preserving original-text offset spans."""
    if not text:
        return NormalizedText(original=text, text="", char_spans=())
    chars, spans = _strip_cf_and_cluster_nfkc(text)
    chars, spans = _fold_case_homoglyphs_punct(chars, spans)
    chars, spans = _collapse_whitespace_and_punct(chars, spans)
    chars, spans = _rejoin_spaced_letters(chars, spans)
    chars, spans = _fold_leetspeak(chars, spans)
    chars, spans = _collapse_repeated_letters(chars, spans)
    chars, spans = _collapse_whitespace_and_punct(chars, spans)
    return NormalizedText(
        original=text,
        text="".join(chars),
        char_spans=tuple(spans),
    )
