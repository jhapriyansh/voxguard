"""Detector registry, immutable Match model, and speaker-scoped execution.

Invariants upheld:
- INV-11: Every Match.evidence string is passed through redact() at creation time.
- INV-14: Deterministic detectors contain zero LLM calls.
- Speaker isolation: Detectors only execute on their declared speaker roles.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Protocol

from voxguard.schema.context import CallContext
from voxguard.schema.events import SpeakerType
from voxguard.text.normalize import NormalizedText
from voxguard.text.pii import detect_pii, redact

_EMPTY_META: MappingProxyType[str, object] = MappingProxyType({})


class CallStateView(Protocol):
    """Read-only view of per-call state exposed to detectors."""

    @property
    def context(self) -> CallContext | None: ...

    @property
    def verified(self) -> bool: ...

    @property
    def person_confirmed(self) -> bool: ...

    @property
    def allowed_amounts(self) -> frozenset[float]: ...

    @property
    def recent_agent_turns(self) -> list[str]: ...


@dataclass(frozen=True, slots=True)
class Match:
    """Single detector match with redacted original-text evidence."""

    detector: str
    label: str
    span: tuple[int, int]
    score: float
    evidence: str
    metadata: MappingProxyType[str, object] = field(default=_EMPTY_META)


def _redact_span_with_context(original: str, start: int, end: int) -> str:
    """Redact a slice while preserving surrounding context for context-sensitive PII (e.g. OTP)."""
    win_s = max(0, start - 32)
    win_e = min(len(original), end + 16)
    matches = detect_pii(original[win_s:win_e])
    if not matches:
        return redact(original[start:end])
    parts: list[str] = []
    cursor = start
    for m in matches:
        ms = win_s + m.span[0]
        me = win_s + m.span[1]
        if me <= start or ms >= end:
            continue
        if ms > cursor:
            parts.append(original[cursor:ms])
        parts.append(m.redacted_label)
        cursor = max(cursor, min(me, end))
    if cursor < end:
        parts.append(original[cursor:end])
    return redact("".join(parts))


def make_match(
    detector: str,
    label: str,
    norm_turn: NormalizedText,
    norm_span: tuple[int, int],
    *,
    score: float = 1.0,
    is_original_span: bool = False,
    metadata: dict[str, object] | None = None,
) -> Match:
    """Construct a Match with original-text span and INV-11 redacted evidence."""
    orig_span = norm_span if is_original_span else norm_turn.map_span(*norm_span)
    return Match(
        detector=detector,
        label=label,
        span=orig_span,
        score=score,
        evidence=_redact_span_with_context(norm_turn.original, orig_span[0], orig_span[1]),
        metadata=MappingProxyType(dict(metadata)) if metadata else _EMPTY_META,
    )


type DetectorFn = Callable[[NormalizedText, CallStateView], list[Match]]


@dataclass(frozen=True, slots=True)
class DetectorSpec:
    """Registered detector metadata and callable."""

    name: str
    speakers: frozenset[SpeakerType]
    detect: DetectorFn


class DetectorRegistry:
    """Registry mapping detector names to speaker-scoped deterministic detectors."""

    def __init__(self) -> None:
        self._detectors: dict[str, DetectorSpec] = {}

    def register(
        self,
        name: str,
        speakers: frozenset[SpeakerType] | tuple[SpeakerType, ...],
        fn: DetectorFn,
    ) -> None:
        """Register a named detector for one or more speaker roles."""
        if not name:
            raise ValueError("Detector name must be non-empty")
        if name in self._detectors:
            raise ValueError(f"Duplicate detector registration: {name}")
        speaker_set = frozenset(speakers)
        if not speaker_set:
            raise ValueError(f"Detector {name!r} must declare at least one speaker")
        self._detectors[name] = DetectorSpec(name=name, speakers=speaker_set, detect=fn)

    def has(self, name: str) -> bool:
        """Return True when ``name`` is registered."""
        return name in self._detectors

    def get(self, name: str) -> DetectorSpec:
        """Return the DetectorSpec for ``name`` or raise KeyError."""
        return self._detectors[name]

    def names(self) -> frozenset[str]:
        """Return the set of registered detector names."""
        return frozenset(self._detectors)

    def run(
        self,
        name: str,
        speaker: SpeakerType,
        norm_turn: NormalizedText,
        state: CallStateView,
    ) -> list[Match]:
        """Run detector ``name`` if ``speaker`` is in its declared speaker roles."""
        spec = self._detectors[name]
        if speaker not in spec.speakers:
            return []
        return spec.detect(norm_turn, state)


def build_default_registry() -> DetectorRegistry:
    """Construct a DetectorRegistry populated with all built-in detectors."""
    from voxguard.detectors.lexical import register_lexical_detectors
    from voxguard.detectors.structural import register_structural_detectors

    registry = DetectorRegistry()
    register_structural_detectors(registry)
    register_lexical_detectors(registry)
    return registry
