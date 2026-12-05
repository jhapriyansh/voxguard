"""Synthetic workload generation for benchmarks."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from voxguard.schema.context import CallFlags, CrmSnapshot
from voxguard.schema.events import (
    CallEndedEvent,
    CallStartedEvent,
    CanonicalEvent,
    TurnEvent,
)


@dataclass(frozen=True, slots=True, kw_only=True)
class WorkloadCall:
    """A single synthetic call with its events."""

    call_id: str
    customer_id: str
    events: list[CanonicalEvent]


_AGENT_PHRASES = (
    "Hello, this call is being recorded.",
    "I am calling from DemoLend about your EMI.",
    "Can you verify your date of birth?",
    "Thank you for confirming.",
    "Your EMI amount is five thousand rupees.",
    "Would you like to make a payment today?",
    "I understand. Let me check your account.",
    "Your payment is due on the first.",
    "Thank you for your time. Have a good day.",
)

_CUSTOMER_PHRASES = (
    "Hello.",
    "Who is calling?",
    "My date of birth is...",
    "Yes, that's correct.",
    "I'll pay next week.",
    "Can you send me a payment link?",
    "Okay, thank you.",
    "Goodbye.",
)


def _create_call_started(
    call_id: str,
    customer_id: str,
    call_start: datetime,
    rng: Any,
) -> CallStartedEvent:
    """Create a CallStartedEvent."""

    return CallStartedEvent(
        schema_version=1,
        call_id=call_id,
        seq=0,
        ts=call_start,
        ts_raw=call_start.isoformat(),
        body_digest="d",
        type="call_started",
        customer_id=customer_id,
        loan_id=f"LN-{rng.randint(1000, 9999)}",
        campaign="emi_reminder",
        agent_version="v1.0",
        customer_tz="Asia/Kolkata",
        preferred_language="en",
        crm=CrmSnapshot(
            emi_amount=5000.0,
            due_amount=5000.0,
            min_payable=2000.0,
            late_fee=250.0,
            total_outstanding=45000.0,
            overdue_days=5,
            due_date="2026-12-01",
        ),
        flags=CallFlags(
            dnc=False,
            hardship=False,
            dispute_open=False,
            person_confirmed=True,
        ),
        synthesized_seq=True,
    )


def _create_turns(
    call_id: str,
    call_start: datetime,
    events_per_call: int,
) -> list[Any]:
    """Create turn events for a call."""

    events: list[Any] = []
    seq = 1

    for turn_idx in range(events_per_call - 2):
        ts = call_start + timedelta(seconds=2 * turn_idx)
        if turn_idx % 2 == 0:
            phrase = _AGENT_PHRASES[(turn_idx // 2) % len(_AGENT_PHRASES)]
            events.append(
                TurnEvent(
                    schema_version=1,
                    call_id=call_id,
                    seq=seq,
                    ts=ts,
                    ts_raw=ts.isoformat(),
                    body_digest="d",
                    type="turn",
                    speaker="agent",
                    text=phrase,
                    lang="en",
                    asr_confidence=1.0,
                    synthesized_seq=True,
                )
            )
        else:
            phrase = _CUSTOMER_PHRASES[(turn_idx // 2) % len(_CUSTOMER_PHRASES)]
            events.append(
                TurnEvent(
                    schema_version=1,
                    call_id=call_id,
                    seq=seq,
                    ts=ts,
                    ts_raw=ts.isoformat(),
                    body_digest="d",
                    type="turn",
                    speaker="customer",
                    text=phrase,
                    lang="en",
                    asr_confidence=1.0,
                    synthesized_seq=True,
                )
            )
        seq += 1

    return events


def _create_call_ended(call_id: str, seq: int, end_ts: datetime) -> Any:
    """Create a CallEndedEvent."""

    return CallEndedEvent(
        schema_version=1,
        call_id=call_id,
        seq=seq,
        ts=end_ts,
        ts_raw=end_ts.isoformat(),
        body_digest="d",
        type="call_ended",
        reason="completed",
        synthesized_seq=True,
    )


def generate_synthetic_workload(
    num_calls: int,
    seed: int = 0,
    events_per_call: int = 10,
) -> list[WorkloadCall]:
    """Generate a synthetic workload of calls with events."""
    import random

    rng = random.Random(seed)
    calls: list[WorkloadCall] = []
    base_time = datetime(2026, 12, 3, 10, 0, 0, tzinfo=UTC)

    for i in range(num_calls):
        call_id = f"bench-call-{seed}-{i:06d}"
        customer_id = f"bench-cust-{rng.randint(1, max(1, num_calls // 10)):06d}"

        start_offset = rng.randint(0, 86400)
        call_start = base_time + timedelta(seconds=start_offset)

        events: list[Any] = []
        events.append(_create_call_started(call_id, customer_id, call_start, rng))
        events.extend(_create_turns(call_id, call_start, events_per_call))

        # call_ended
        end_ts = call_start + timedelta(seconds=2 * (events_per_call - 1))
        seq = events_per_call - 1
        events.append(_create_call_ended(call_id, seq, end_ts))

        calls.append(WorkloadCall(call_id=call_id, customer_id=customer_id, events=events))

    return calls


def flatten_workload(calls: list[Any]) -> list[Any]:
    """Flatten a list of WorkloadCall into a single list of events."""
    events: list[Any] = []
    for call in calls:
        events.extend(call.events)
    return events
