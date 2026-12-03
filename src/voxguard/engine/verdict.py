"""Three-valued verdict model and redacted finding records.

Invariants upheld:
- Ordering: VIOLATION > INDETERMINATE > PASS (fail-closed, never silently passes).
- INV-10: Every Finding and CallVerdict records the policy pack SHA-256 hash.
- INV-11: Finding.evidence is always scrubbed through redact().
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal

from voxguard.text.pii import redact

type VerdictStatus = Literal["PASS", "INDETERMINATE", "VIOLATION"]
type FindingStatus = Literal["INDETERMINATE", "VIOLATION"]

VERDICT_RANK: MappingProxyType[VerdictStatus, int] = MappingProxyType(
    {
        "PASS": 0,
        "INDETERMINATE": 1,
        "VIOLATION": 2,
    }
)


def worst_verdict(*statuses: VerdictStatus) -> VerdictStatus:
    """Return the worst verdict under VIOLATION > INDETERMINATE > PASS."""
    best: VerdictStatus = "PASS"
    best_rank = 0
    for st in statuses:
        rank = VERDICT_RANK[st]
        if rank > best_rank:
            best = st
            best_rank = rank
    return best


@dataclass(frozen=True, slots=True)
class Finding:
    """Immutable compliance finding emitted during streaming or at call closure."""

    call_id: str
    rule_id: str
    rule_name: str
    rule_version: str
    severity: str
    kind: str
    status: FindingStatus
    seq: int
    emitted_at_event_index: int
    evidence: str
    evidence_key: str
    pack_hash: str
    tier: str = "deterministic"
    confidence: float = 1.0
    span: tuple[int, int] | None = None

    @classmethod
    def create(
        cls,
        *,
        call_id: str,
        rule_id: str,
        rule_name: str,
        rule_version: str,
        severity: str,
        kind: str,
        status: FindingStatus,
        seq: int,
        emitted_at_event_index: int,
        evidence: str,
        evidence_key: str,
        pack_hash: str,
        tier: str = "deterministic",
        confidence: float = 1.0,
        span: tuple[int, int] | None = None,
    ) -> Finding:
        """Construct a Finding while enforcing INV-11 redaction on evidence."""
        return cls(
            call_id=call_id,
            rule_id=rule_id,
            rule_name=rule_name,
            rule_version=rule_version,
            severity=severity,
            kind=kind,
            status=status,
            seq=seq,
            emitted_at_event_index=emitted_at_event_index,
            evidence=redact(evidence),
            evidence_key=evidence_key,
            pack_hash=pack_hash,
            tier=tier,
            confidence=confidence,
            span=span,
        )


@dataclass(frozen=True, slots=True)
class CallVerdict:
    """Final aggregated three-valued compliance verdict for a single call."""

    call_id: str
    customer_id: str | None
    verdict: VerdictStatus
    rule_verdicts: MappingProxyType[str, VerdictStatus]
    findings: tuple[Finding, ...]
    pack_hash: str
    degraded: bool
    synthesized_seq: bool
    event_count: int
