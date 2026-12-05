"""Tests for chaos harness (INV-02, INV-03, INV-04)."""

from __future__ import annotations

from voxguard.chaos import ChaosConfig, ChaosHarness, inject_chaos
from voxguard.schema.events import CallEndedEvent, CallStartedEvent, TurnEvent


def _make_events() -> list:
    """Create a simple call trace for testing."""
    from datetime import datetime, timedelta, timezone

    base = datetime(2026, 12, 3, 10, 0, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    return [
        CallStartedEvent(
            schema_version=1,
            call_id="c1",
            seq=0,
            ts=base,
            ts_raw=base.isoformat(),
            body_digest="d",
            type="call_started",
            customer_id="cust-1",
            loan_id="L1",
            campaign="test",
            agent_version="v1",
            customer_tz="Asia/Kolkata",
            preferred_language="en",
            crm={
                "emi_amount": 5000,
                "due_amount": 5000,
                "min_payable": 2000,
                "late_fee": 250,
                "total_outstanding": 45000,
                "overdue_days": 5,
                "due_date": "2026-12-01",
            },
            flags={
                "dnc": False,
                "hardship": False,
                "dispute_open": False,
                "person_confirmed": True,
            },
        ),
        TurnEvent(
            schema_version=1,
            call_id="c1",
            seq=1,
            ts=base + timedelta(seconds=2),
            ts_raw=(base + timedelta(seconds=2)).isoformat(),
            body_digest="d",
            type="turn",
            speaker="agent",
            text="Hello",
        ),
        TurnEvent(
            schema_version=1,
            call_id="c1",
            seq=2,
            ts=base + timedelta(seconds=4),
            ts_raw=(base + timedelta(seconds=4)).isoformat(),
            body_digest="d",
            type="turn",
            speaker="customer",
            text="Hi",
        ),
        CallEndedEvent(
            schema_version=1,
            call_id="c1",
            seq=3,
            ts=base + timedelta(seconds=6),
            ts_raw=(base + timedelta(seconds=6)).isoformat(),
            body_digest="d",
            type="call_ended",
            reason="completed",
        ),
    ]


def test_duplicate_injection():
    """Test duplicate event injection."""
    events = _make_events()
    config = ChaosConfig(duplicate_rate=0.3, seed=42)  # Max allowed rate
    harness = ChaosHarness(config)
    result = harness.apply(events)

    # Should have more events (duplicates added)
    assert len(result) >= len(events)


def test_reorder_within_window():
    """Test reordering within window."""
    events = _make_events()
    # Create more core events for reordering
    from datetime import datetime, timedelta, timezone

    base = datetime(2026, 12, 3, 10, 0, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    core_events = [
        TurnEvent(
            schema_version=1,
            call_id="c1",
            seq=i,
            ts=base + timedelta(seconds=2 * i),
            ts_raw=(base + timedelta(seconds=2 * i)).isoformat(),
            body_digest="d",
            type="turn",
            speaker="agent",
            text=f"Turn {i}",
        )
        for i in range(1, 10)
    ]
    all_events = [events[0]] + core_events + [events[-1]]

    config = ChaosConfig(reorder_window=4, seed=42)
    harness = ChaosHarness(config)
    result = harness.apply(all_events)

    # call_started and call_ended should be in same positions
    assert result[0].type == "call_started"
    assert result[-1].type == "call_ended"


def test_drop_events():
    """Test event dropping."""
    events = _make_events()
    config = ChaosConfig(drop_rate=0.1, seed=42)  # Max allowed rate
    harness = ChaosHarness(config)
    result = harness.apply(events)

    # Some events may be dropped
    assert len(result) <= len(events)


def test_inject_chaos_convenience():
    """Test the inject_chaos convenience function."""
    events = _make_events()
    result = inject_chaos(events, duplicate_rate=0.3, seed=123)
    assert len(result) >= len(events)


def test_chaos_config_validation():
    """Test ChaosConfig validation via ChaosHarness."""
    # Valid configs
    ChaosHarness(ChaosConfig(duplicate_rate=0.3, reorder_window=64, drop_rate=0.1, seed=0))

    # Invalid duplicate_rate
    try:
        ChaosHarness(ChaosConfig(duplicate_rate=0.31))
        raise AssertionError("Should have raised ValueError")
    except ValueError:
        pass

    # Invalid reorder_window
    try:
        ChaosHarness(ChaosConfig(reorder_window=65))
        raise AssertionError("Should have raised ValueError")
    except ValueError:
        pass

    # Invalid drop_rate
    try:
        ChaosHarness(ChaosConfig(drop_rate=0.11))
        raise AssertionError("Should have raised ValueError")
    except ValueError:
        pass
