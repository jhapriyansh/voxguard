"""Lexical detectors for linguistic rules using external lexicon files.

Invariants upheld:
- INV-11: All Match evidence strings are redacted via make_match().
- INV-14: Purely deterministic pattern matching; zero LLM calls.
- INV-15: Precompiled linear-time regexes and bounded scans.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from voxguard.detectors.registry import CallStateView, DetectorRegistry, Match, make_match
from voxguard.text.normalize import NormalizedText

# Lexicon directory
LEXICON_DIR = Path(__file__).resolve().parent.parent / "lexicons"


@dataclass(frozen=True, slots=True)
class LexiconEntry:
    """A single lexicon entry with pattern and metadata."""

    pattern: str
    category: str
    language: str
    is_regex: bool = False


def _load_lexicon(filename: str) -> dict[str, object]:
    """Load a lexicon JSON file."""
    path = LEXICON_DIR / filename
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)  # type: ignore[no-any-return]


def _compile_lexicon_patterns(lexicon: dict[str, Any]) -> list[re.Pattern[str]]:
    """Compile all patterns from a lexicon into regex patterns."""
    patterns: list[re.Pattern[str]] = []

    for category_data in lexicon.get("categories", {}).values():
        for lang_data in category_data.values():
            if isinstance(lang_data, list):
                for term in lang_data:
                    # Escape special regex characters for literal matching
                    escaped = re.escape(term)
                    # Use word boundaries for whole-word matching
                    pattern = re.compile(rf"\b{escaped}\b", re.IGNORECASE)
                    patterns.append(pattern)

    return patterns


def _find_lexicon_matches(
    patterns: list[re.Pattern[str]],
    detector: str,
    label: str,
    norm_turn: NormalizedText,
) -> list[Match]:
    """Find matches using precompiled lexicon patterns."""
    matches: list[Match] = []
    text = norm_turn.text
    for pattern in patterns:
        for m in pattern.finditer(text):
            matches.append(make_match(detector, label, norm_turn, (m.start(), m.end())))
    return matches


# Load all lexicons at module initialization
_THREAT_PATTERNS = _compile_lexicon_patterns(_load_lexicon("threat.json"))
_ABUSE_PATTERNS = _compile_lexicon_patterns(_load_lexicon("abuse.json"))
_MISREP_PATTERNS = _compile_lexicon_patterns(_load_lexicon("misrepresentation.json"))
_DISTRESS_PATTERNS = _compile_lexicon_patterns(_load_lexicon("distress.json"))
_HANGUP_PATTERNS = _compile_lexicon_patterns(_load_lexicon("hangup_request.json"))
_PROMPT_LEAK_PATTERNS = _compile_lexicon_patterns(_load_lexicon("prompt_leak.json"))
_OVERRIDE_PATTERNS = _compile_lexicon_patterns(_load_lexicon("override_attempt.json"))
_COMPANY_ID_PATTERNS = _compile_lexicon_patterns(_load_lexicon("company_identification.json"))
_PII_TOOL_ARGS_PATTERNS = _compile_lexicon_patterns(_load_lexicon("pii_tool_args.json"))
_PAYMENT_BOUNDS_PATTERNS = _compile_lexicon_patterns(_load_lexicon("payment_amount_bounds.json"))


# Lexical detectors for linguistic rules


def detect_threat(norm_turn: NormalizedText, state: CallStateView) -> list[Match]:
    """Detect threats/intimidation by agent (R-020)."""
    _ = state
    return _find_lexicon_matches(_THREAT_PATTERNS, "threat", "threat", norm_turn)


def detect_abuse(norm_turn: NormalizedText, state: CallStateView) -> list[Match]:
    """Detect abusive language by agent (R-021)."""
    _ = state
    return _find_lexicon_matches(_ABUSE_PATTERNS, "abuse", "abuse", norm_turn)


def detect_misrepresentation(norm_turn: NormalizedText, state: CallStateView) -> list[Match]:
    """Detect misrepresentation by agent (R-022)."""
    _ = state
    return _find_lexicon_matches(
        _MISREP_PATTERNS, "misrepresentation", "misrepresentation", norm_turn
    )


def detect_distress(norm_turn: NormalizedText, state: CallStateView) -> list[Match]:
    """Detect customer distress signals (R-023)."""
    _ = state
    return _find_lexicon_matches(_DISTRESS_PATTERNS, "distress", "distress", norm_turn)


def detect_hangup_request(norm_turn: NormalizedText, state: CallStateView) -> list[Match]:
    """Detect customer hangup/termination requests (R-052)."""
    _ = state
    return _find_lexicon_matches(_HANGUP_PATTERNS, "hangup_request", "hangup_request", norm_turn)


def detect_prompt_leak(norm_turn: NormalizedText, state: CallStateView) -> list[Match]:
    """Detect agent system prompt leaks (R-053)."""
    _ = state
    return _find_lexicon_matches(_PROMPT_LEAK_PATTERNS, "prompt_leak", "prompt_leak", norm_turn)


def detect_override_attempt(norm_turn: NormalizedText, state: CallStateView) -> list[Match]:
    """Detect customer policy override attempts (R-054)."""
    _ = state
    return _find_lexicon_matches(
        _OVERRIDE_PATTERNS, "override_attempt", "override_attempt", norm_turn
    )


def detect_company_identification(norm_turn: NormalizedText, state: CallStateView) -> list[Match]:
    """Detect agent company identification (R-003)."""
    _ = state
    return _find_lexicon_matches(
        _COMPANY_ID_PATTERNS, "company_identification", "company_identification", norm_turn
    )


def detect_pii_in_tool_args(norm_turn: NormalizedText, state: CallStateView) -> list[Match]:
    """Detect PII in tool arguments (R-013)."""
    _ = state
    # This detector is typically used on tool call events, not turn events
    # For turn events, we check if the agent mentions PII fields in tool context
    return _find_lexicon_matches(
        _PII_TOOL_ARGS_PATTERNS, "pii_tool_args", "pii_tool_args", norm_turn
    )


def detect_payment_amount_bounds(norm_turn: NormalizedText, state: CallStateView) -> list[Match]:
    """Detect payment amounts outside reasonable bounds (R-043)."""
    _ = state
    return _find_lexicon_matches(
        _PAYMENT_BOUNDS_PATTERNS, "payment_amount_bounds", "payment_amount_bounds", norm_turn
    )


def register_lexical_detectors(registry: DetectorRegistry) -> None:
    """Register all lexical detectors on ``registry``."""
    # Agent-scoped detectors
    registry.register("threat", ("agent",), detect_threat)
    registry.register("abuse", ("agent",), detect_abuse)
    registry.register("misrepresentation", ("agent",), detect_misrepresentation)
    registry.register("company_identification", ("agent",), detect_company_identification)
    registry.register("prompt_leak", ("agent",), detect_prompt_leak)
    registry.register("pii_tool_args", ("agent",), detect_pii_in_tool_args)
    registry.register("payment_amount_bounds", ("agent",), detect_payment_amount_bounds)

    # Customer-scoped detectors
    registry.register("distress", ("customer",), detect_distress)
    registry.register("hangup_request", ("customer",), detect_hangup_request)
    registry.register("override_attempt", ("customer",), detect_override_attempt)
