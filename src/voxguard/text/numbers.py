"""Deterministic monetary amount extraction from English and Hinglish agent speech.

Invariants upheld:
- INV-15: Linear-time O(N) tokenization and parsing with no backtracking regexes.
- Precision: Dates, phone numbers, percentages, ordinals, and account/loan IDs are excluded.
- Exact spans: Every AmountMention.span refers to half-open indices in the input text.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from voxguard.text._number_words import (
    CONTEXT_CUES,
    CURRENCY_WORDS,
    ENGLISH_TENS,
    ENGLISH_UNITS,
    HINGLISH_NUMBERS,
    HINGLISH_REQUIRES_SCALE,
    NEGATIVE_FOLLOWING_UNITS,
    NEGATIVE_PRECEDING_LABELS,
    SCALES,
)

_MONTHS = frozenset(
    {
        "january",
        "jan",
        "february",
        "feb",
        "march",
        "mar",
        "april",
        "apr",
        "may",
        "june",
        "jun",
        "july",
        "jul",
        "august",
        "aug",
        "september",
        "sep",
        "sept",
        "october",
        "oct",
        "november",
        "nov",
        "december",
        "dec",
    }
)

_ALL_NEG_PRE = NEGATIVE_PRECEDING_LABELS | _MONTHS
_ALL_NEG_POST = NEGATIVE_FOLLOWING_UNITS | _MONTHS

_WESTERN_NUM_RE = re.compile(r"^\d{1,3}(?:,\d{3})+(?:\.\d+)?$")
_INDIAN_NUM_RE = re.compile(r"^\d{1,2}(?:,\d{2})+,\d{3}(?:\.\d+)?$")
_PLAIN_NUM_RE = re.compile(r"^\d+(?:\.\d+)?$")
_ATTACHED_UNIT_RE = re.compile(
    r"^(\d+(?:,\d{2,3})*(?:\.\d+)?)(k|lac|lacs|lakh|lakhs|cr|crore|crores|rs|inr)$"
)
_ATTACHED_CURR_RE = re.compile(r"^(rs|inr)\.?(\d+(?:,\d{2,3})*(?:\.\d+)?)$")
_SENTENCE_BREAKS = frozenset(".!?;\n")


@dataclass(frozen=True, slots=True)
class AmountMention:
    """Extracted monetary amount and its span in the source text."""

    value: float
    span: tuple[int, int]
    raw: str
    has_currency: bool
    has_context_cue: bool


@dataclass(frozen=True, slots=True)
class _Token:
    raw: str
    norm: str
    start: int
    end: int
    is_break: bool = False


@dataclass(slots=True)
class _PhraseState:
    total: float = 0.0
    current: float = 0.0
    last_scale: float = float("inf")
    last_was_scale: bool = False
    word_only: bool = True
    had_scale_or_commas: bool = False
    any_digit: bool = False


def _split_attached_token(raw: str, start: int, end: int) -> list[_Token]:
    """Split attached currency/unit tokens such as '₹12,500', 'Rs.500', or '12.5k'."""
    if raw.startswith("₹") and len(raw) > 1:
        return [_Token("₹", "₹", start, start + 1)] + _split_attached_token(raw[1:], start + 1, end)
    if raw.endswith("/-") and len(raw) > 2:
        return _split_attached_token(raw[:-2], start, end - 2) + [_Token("/-", "/-", end - 2, end)]
    if raw.endswith("%") and len(raw) > 1:
        return _split_attached_token(raw[:-1], start, end - 1) + [_Token("%", "%", end - 1, end)]
    norm = raw.casefold().rstrip(".")
    if m_curr := _ATTACHED_CURR_RE.match(norm):
        prefix, num_part = m_curr.group(1), m_curr.group(2)
        split_at = start + len(raw) - len(num_part)
        return [
            _Token(raw[: split_at - start], prefix, start, split_at),
            _Token(raw[split_at - start :], num_part, split_at, end),
        ]
    if m_unit := _ATTACHED_UNIT_RE.match(norm):
        num_part, suffix = m_unit.group(1), m_unit.group(2)
        split_at = start + len(num_part)
        return [
            _Token(raw[: len(num_part)], num_part, start, split_at),
            _Token(raw[len(num_part) :], suffix, split_at, end),
        ]
    if "-" in raw and not raw[0].isdigit() and raw.replace("-", "").isalpha():
        parts: list[_Token] = []
        pos = start
        for piece in raw.split("-"):
            if piece:
                parts.append(_Token(piece, piece.casefold(), pos, pos + len(piece)))
            pos += len(piece) + 1
        return parts
    return [_Token(raw, norm, start, end)]


def _tokenize(text: str) -> list[_Token]:
    """Tokenize text linearly while preserving exact half-open character offsets."""
    tokens: list[_Token] = []
    n = len(text)
    i = 0
    while i < n:
        ch = text[i]
        if ch.isspace():
            if ch == "\n":
                tokens.append(_Token(ch, ch, i, i + 1, is_break=True))
            i += 1
            continue
        if ch in ".,!?;:()[]{}\"'#":
            tokens.append(_Token(ch, ch, i, i + 1, is_break=ch in _SENTENCE_BREAKS))
            i += 1
            continue
        if ch in {"₹", "%"}:
            tokens.append(_Token(ch, ch, i, i + 1))
            i += 1
            continue
        j = i + 1
        while j < n and not text[j].isspace() and text[j] not in "!?;:()[]{}\"'#₹%":
            if text[j] in ".,":
                is_abbrev_dot = text[j] == "." and text[i:j].casefold() == "rs"
                if is_abbrev_dot:
                    j += 1
                    break
                if j + 1 >= n or not text[j + 1].isdigit():
                    break
            j += 1
        tokens.extend(_split_attached_token(text[i:j], i, j))
        i = j
    return tokens


def _parse_digit_token(norm: str) -> tuple[float, bool] | None:
    """Parse plain, Western, or Indian comma-grouped numbers."""
    if _PLAIN_NUM_RE.match(norm):
        return float(norm), False
    if _WESTERN_NUM_RE.match(norm) or _INDIAN_NUM_RE.match(norm):
        return float(norm.replace(",", "")), True
    return None


def _is_excluded_digit_token(norm: str, has_currency: bool) -> bool:
    """Reject phone-length bare integers when no currency/comma structure is present."""
    if has_currency or "," in norm or "." in norm:
        return False
    return len(norm) >= 9


def _word_value(tokens: list[_Token], idx: int) -> float | None:
    """Return numeric value if token at idx is an English or Hinglish number word."""
    norm = tokens[idx].norm
    if norm in ENGLISH_UNITS:
        return float(ENGLISH_UNITS[norm])
    if norm in ENGLISH_TENS:
        return float(ENGLISH_TENS[norm])
    if norm in HINGLISH_NUMBERS:
        if norm in HINGLISH_REQUIRES_SCALE and (
            idx + 1 >= len(tokens) or tokens[idx + 1].norm not in SCALES
        ):
            return None
        return float(HINGLISH_NUMBERS[norm])
    if norm == "a" and idx + 1 < len(tokens) and tokens[idx + 1].norm in SCALES:
        return 1.0
    return None


def _can_bridge_and(tokens: list[_Token], idx: int, state: _PhraseState) -> bool:
    """Return True if 'and' at idx bridges a compound number rather than separating two amounts."""
    if not state.last_was_scale or idx + 1 >= len(tokens):
        return False
    nxt = tokens[idx + 1]
    nxt_digit = _parse_digit_token(nxt.norm)
    nxt_val = nxt_digit[0] if nxt_digit is not None else _word_value(tokens, idx + 1)
    if nxt_val is None or nxt_val >= state.last_scale:
        return False
    if idx + 2 < len(tokens) and tokens[idx + 2].norm in SCALES:
        nxt_scale = SCALES[tokens[idx + 2].norm]
        if state.total > 0 and nxt_scale >= state.last_scale:
            return False
    return True


def _apply_scale(state: _PhraseState, scale: int) -> bool:
    """Apply a scale multiplier (hundred, thousand, lakh, crore) if descending validly."""
    if state.total > 0 and scale >= state.last_scale:
        return False
    if scale == 100 and 0 < state.current < 100:
        state.current *= scale
    elif state.current > 0:
        state.total += state.current * scale
        state.current = 0.0
    else:
        state.total *= scale
    state.last_scale = float(scale)
    state.last_was_scale = True
    state.had_scale_or_commas = True
    return True


def _parse_number_phrase(
    tokens: list[_Token],
    start_idx: int,
    has_prefix_currency: bool,
) -> tuple[float, int, bool, bool] | None:
    """Parse a single or compound number phrase starting at start_idx."""
    n = len(tokens)
    state = _PhraseState()
    i = start_idx
    while i < n:
        tok = tokens[i]
        if tok.is_break:
            break
        if tok.norm == "and":
            if not _can_bridge_and(tokens, i, state):
                break
            i += 1
            continue
        if (digit_parsed := _parse_digit_token(tok.norm)) is not None:
            val, had_commas = digit_parsed
            if _is_excluded_digit_token(tok.norm, has_prefix_currency):
                break
            if (state.current > 0 and not state.last_was_scale) or (
                state.last_was_scale and val >= state.last_scale
            ):
                break
            state.current += val
            state.any_digit = True
            state.word_only = False
            state.last_was_scale = False
            state.had_scale_or_commas = state.had_scale_or_commas or had_commas
            i += 1
            continue
        if (word_val := _word_value(tokens, i)) is not None:
            if state.current > 0 and not state.last_was_scale:
                rem = state.current % 100
                if rem % 10 == 0 and 20 <= rem <= 90 and 1 <= word_val <= 9:
                    state.current += word_val
                    i += 1
                    continue
                break
            if state.last_was_scale and word_val >= state.last_scale:
                break
            state.current += word_val
            state.last_was_scale = False
            i += 1
            continue
        if tok.norm in SCALES and (state.current > 0 or state.total > 0):
            if not _apply_scale(state, SCALES[tok.norm]):
                break
            i += 1
            continue
        break
    if i == start_idx or (not state.any_digit and state.current == 0.0 and state.total == 0.0):
        return None
    return (state.total + state.current, i, state.word_only, state.had_scale_or_commas)


def _has_negative_boundary(tokens: list[_Token], p_start: int, p_end: int) -> bool:
    """Return True if adjacent tokens indicate a non-monetary ID, date, phone, or percent."""
    if p_start > 0:
        prev = tokens[p_start - 1]
        if prev.norm in _ALL_NEG_PRE or prev.raw in {"#", "+", "/"}:
            return True
        if prev.norm == ":" and p_start >= 2:
            return True
        if (
            prev.norm == ","
            and p_start >= 3
            and tokens[p_start - 2].norm.isdigit()
            and tokens[p_start - 3].norm in _MONTHS
        ):
            return True
    if p_end < len(tokens):
        nxt = tokens[p_end]
        if nxt.norm in _ALL_NEG_POST or nxt.raw in {"/", ":"}:
            return True
        if nxt.norm == "per" and p_end + 1 < len(tokens) and tokens[p_end + 1].norm == "cent":
            return True
    return False


def _has_context_cue(tokens: list[_Token], p_start: int, p_end: int) -> bool:
    """Check for a financial context cue within [-8, +4] tokens without crossing breaks."""
    for idx in range(p_start - 1, max(-1, p_start - 9), -1):
        if tokens[idx].is_break:
            break
        if tokens[idx].norm in CONTEXT_CUES:
            return True
    for idx in range(p_end, min(len(tokens), p_end + 5)):
        if tokens[idx].is_break:
            break
        if tokens[idx].norm in CONTEXT_CUES:
            return True
    return False


def extract_amounts(text: str) -> tuple[AmountMention, ...]:
    """Extract monetary amounts and their exact spans from agent/customer speech."""
    if not text:
        return ()
    tokens = _tokenize(text)
    mentions: list[AmountMention] = []
    n = len(tokens)
    i = 0
    while i < n:
        tok = tokens[i]
        has_prefix_currency = tok.norm == "₹" or tok.norm in CURRENCY_WORDS
        num_start = i + 1 if has_prefix_currency else i
        if num_start >= n or (
            _parse_digit_token(tokens[num_start].norm) is None
            and _word_value(tokens, num_start) is None
        ):
            i += 1
            continue
        if (parsed := _parse_number_phrase(tokens, num_start, has_prefix_currency)) is None:
            i += 1
            continue
        value, num_end, word_only, had_scale_or_commas = parsed
        suffix_currency = num_end < n and tokens[num_end].norm in CURRENCY_WORDS
        has_currency = has_prefix_currency or suffix_currency
        span_end = num_end + 1 if suffix_currency else num_end
        if span_end < n and tokens[span_end].norm == "/-":
            span_end += 1
            has_currency = True
        if _has_negative_boundary(tokens, i, span_end):
            i = span_end
            continue
        has_cue = _has_context_cue(tokens, i, span_end)
        if word_only and not has_currency and not had_scale_or_commas and value < 100:
            i = span_end
            continue
        if not has_currency and not has_cue:
            i = span_end
            continue
        s_char, e_char = tokens[i].start, tokens[span_end - 1].end
        mentions.append(
            AmountMention(
                value=round(value, 2),
                span=(s_char, e_char),
                raw=text[s_char:e_char],
                has_currency=has_currency,
                has_context_cue=has_cue,
            )
        )
        i = span_end
    return tuple(mentions)
