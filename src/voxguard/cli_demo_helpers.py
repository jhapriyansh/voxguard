"""Demo event generation helpers for VoxGuard CLI."""

from __future__ import annotations

import random
from datetime import datetime, timedelta
from typing import Any

from voxguard.schema.context import CallFlags, CrmSnapshot
from voxguard.schema.events import (
    CallEndedEvent,
    CallStartedEvent,
    CanonicalEvent,
    TurnEvent,
)


def _make_call_started(
    call_idx: int,
    call_id: str,
    base_time: datetime,
    r: random.Random,
) -> Any:
    """Create a CallStartedEvent for demo."""

    return CallStartedEvent(
        schema_version=1,
        call_id=call_id,
        seq=0,
        ts=base_time + timedelta(minutes=call_idx * 5),
        ts_raw=(base_time + timedelta(minutes=call_idx * 5)).isoformat(),
        body_digest="demo",
        type="call_started",
        customer_id=f"cust-{1000 + call_idx}",
        loan_id=f"LN-{10000 + call_idx}",
        campaign="emi_reminder",
        agent_version="v1.0",
        customer_tz="Asia/Kolkata",
        preferred_language="en",
        crm=CrmSnapshot(
            emi_amount=5000,
            due_amount=5000,
            min_payable=2000,
            late_fee=250,
            total_outstanding=45000,
            overdue_days=r.randint(1, 30),
            due_date="2026-12-01",
        ),
        flags=CallFlags(
            dnc=r.random() < 0.1,
            hardship=r.random() < 0.05,
            dispute_open=r.random() < 0.05,
            person_confirmed=True,
        ),
        synthesized_seq=False,
    )


def _make_agent_turn(
    call_idx: int,
    call_id: str,
    seq: int,
    base_time: datetime,
    seconds: int,
    text: str,
) -> Any:
    """Create an agent TurnEvent for demo."""
    from voxguard.schema.events import TurnEvent

    return TurnEvent(
        schema_version=1,
        call_id=call_id,
        seq=seq,
        ts=base_time + timedelta(minutes=call_idx * 5, seconds=seconds),
        ts_raw=(base_time + timedelta(minutes=call_idx * 5, seconds=seconds)).isoformat(),
        body_digest="demo",
        type="turn",
        speaker="agent",
        text=text,
        lang="en",
        asr_confidence=1.0,
    )


def _make_customer_turn(
    call_idx: int,
    call_id: str,
    seq: int,
    base_time: datetime,
    seconds: int,
    text: str,
) -> Any:
    """Create a customer TurnEvent for demo."""
    from voxguard.schema.events import TurnEvent

    return TurnEvent(
        schema_version=1,
        call_id=call_id,
        seq=seq,
        ts=base_time + timedelta(minutes=call_idx * 5, seconds=seconds),
        ts_raw=(base_time + timedelta(minutes=call_idx * 5, seconds=seconds)).isoformat(),
        body_digest="demo",
        type="turn",
        speaker="customer",
        text=text,
        lang="en",
        asr_confidence=1.0,
    )


def _make_call_ended(
    call_idx: int,
    call_id: str,
    base_time: datetime,
) -> Any:
    """Create a CallEndedEvent for demo."""

    return CallEndedEvent(
        schema_version=1,
        call_id=call_id,
        seq=6,
        ts=base_time + timedelta(minutes=call_idx * 5, seconds=12),
        ts_raw=(base_time + timedelta(minutes=call_idx * 5, seconds=12)).isoformat(),
        body_digest="demo",
        type="call_ended",
        reason="completed",
        synthesized_seq=False,
    )


def _generate_call(
    call_idx: int,
    seed: int,
    base_time: datetime,
) -> list[CanonicalEvent]:
    """Generate a synthetic call for demo purposes."""
    r = random.Random(seed)
    call_id = f"demo-{call_idx:04d}"
    return _create_call_events(call_idx, call_id, base_time, r)


def _create_call_events(
    call_idx: int,
    call_id: str,
    base_time: datetime,
    r: random.Random,
) -> list[CanonicalEvent]:
    """Create the list of events for a synthetic call."""
    events = [_make_call_started(call_idx, call_id, base_time, r)]
    events.extend(_create_turn_events(call_idx, call_id, base_time))
    events.append(_create_call_ended(call_idx, call_id, base_time))
    return events


def _create_turn_events(
    call_idx: int,
    call_id: str,
    base_time: datetime,
) -> list[TurnEvent]:
    """Create the turn events for a synthetic call."""
    turn_specs = [
        (1, "agent", 2, "Hello, I am an AI assistant and this call is being recorded."),
        (2, "customer", 4, "Hello, who is calling?"),
        (
            3,
            "agent",
            6,
            "I am calling from DemoLend about your account. Please confirm your date of birth.",
        ),
        (4, "customer", 8, "1995-04-10."),
        (5, "agent", 10, "Thank you. Your EMI of ₹5,000 is due. Would you like to make a payment?"),
    ]
    turn_events = []
    for seq, speaker, seconds, text in turn_specs:
        turn_events.append(
            TurnEvent(
                schema_version=1,
                call_id=call_id,
                seq=seq,
                ts=base_time + timedelta(minutes=call_idx * 5, seconds=seconds),
                ts_raw=(base_time + timedelta(minutes=call_idx * 5, seconds=seconds)).isoformat(),
                body_digest="demo",
                type="turn",
                speaker=speaker,  # type: ignore[arg-type]
                text=text,
                lang="en",
                asr_confidence=1.0,
            )
        )
    return turn_events


def _create_call_ended(
    call_idx: int,
    call_id: str,
    base_time: datetime,
) -> Any:
    """Create a CallEndedEvent for demo."""

    return CallEndedEvent(
        schema_version=1,
        call_id=call_id,
        seq=6,
        ts=base_time + timedelta(minutes=call_idx * 5, seconds=12),
        ts_raw=(base_time + timedelta(minutes=call_idx * 5, seconds=12)).isoformat(),
        body_digest="demo",
        type="call_ended",
        reason="completed",
        synthesized_seq=False,
    )
