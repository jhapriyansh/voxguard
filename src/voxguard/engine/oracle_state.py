"""Oracle state management for whole-transcript evaluation."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from types import MappingProxyType
from typing import Any

from voxguard.detectors.registry import Match


@dataclass(frozen=True, slots=True)
class _OracleState:
    """Accumulated state while scanning a complete transcript once."""

    call_id: str
    customer_id: str | None = None
    loan_id: str | None = None
    campaign: str | None = None
    agent_version: str | None = None
    customer_tz: str | None = None
    preferred_language: str | None = None
    crm: dict[str, Any] | None = None
    flags: dict[str, Any] | None = None
    synthesized_seq: bool = False

    # Derived state
    verified: bool = False
    person_confirmed: bool = False
    wrong_person_reported: bool = False
    within_calling_hours: bool | None = None
    concession_approved: bool = False
    approved_concession_values: frozenset[float] = frozenset()
    allowed_amount_set: frozenset[float] = frozenset()
    optout_active: bool = False
    optout_persuasion_violated: bool = False
    optout_resolved: bool = False

    # Obligations with their trigger seq and max agent turns
    active_obligations: frozenset[str] = frozenset()
    satisfied_obligations: frozenset[str] = frozenset()

    # Events for iteration
    agent_turns: int = 0
    customer_turns: int = 0
    event_count: int = 0
    first_ts: datetime | None = None
    last_ts: datetime | None = None
    call_started_seen: bool = False
    call_ended_seen: bool = False
    pending_tool_calls: MappingProxyType[str, tuple[str, int]] = MappingProxyType({})
    tools_called: frozenset[str] = frozenset()
    tools_succeeded: frozenset[str] = frozenset()
    # Tool call arguments for PII detection (R-013)
    tool_call_args: MappingProxyType[str, dict[str, Any]] = MappingProxyType({})

    # Findings accumulated
    findings: tuple[Match, ...] = ()

    def with_changes(self, **changes: Any) -> _OracleState:
        return replace(self, **changes)
