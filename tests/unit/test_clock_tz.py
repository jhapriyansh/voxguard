"""Unit tests for Clock abstraction and DST-aware IANA time-zone helpers."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta, timezone

import pytest

from voxguard.timeutil import (
    ManualClock,
    SystemClock,
    is_within_calling_hours,
    local_calendar_day,
    resolve_zone,
    rolling_window_start,
    to_customer_local,
)


@pytest.mark.quick
def test_manual_and_system_clock() -> None:
    start = datetime(2026, 12, 3, 5, 30, 0, tzinfo=UTC)
    clock = ManualClock(start, monotonic_start=100.0)
    assert clock.now_utc() == start
    assert clock.monotonic() == 100.0
    after = clock.advance(30.5)
    assert after == datetime(2026, 12, 3, 5, 30, 30, 500000, tzinfo=UTC)
    assert clock.monotonic() == 130.5

    with pytest.raises(ValueError):
        clock.advance(-1.0)
    with pytest.raises(ValueError):
        ManualClock(datetime(2026, 12, 3, 5, 30))

    sys_clock = SystemClock()
    now = sys_clock.now_utc()
    assert now.tzinfo is UTC
    assert sys_clock.monotonic() >= 0.0


@pytest.mark.quick
def test_asia_kolkata_calling_hours_and_calendar_day() -> None:
    # 02:29:59 UTC = 07:59:59 IST (outside); 02:30:00 UTC = 08:00:00 IST (inside)
    t_before = datetime(2026, 12, 3, 2, 29, 59, tzinfo=UTC)
    t_start = datetime(2026, 12, 3, 2, 30, 0, tzinfo=UTC)
    t_inside_end = datetime(2026, 12, 3, 13, 29, 59, tzinfo=UTC)
    t_end = datetime(2026, 12, 3, 13, 30, 0, tzinfo=UTC)

    assert not is_within_calling_hours(t_before, "Asia/Kolkata")
    assert is_within_calling_hours(t_start, "Asia/Kolkata")
    assert is_within_calling_hours(t_inside_end, "Asia/Kolkata")
    assert not is_within_calling_hours(t_end, "Asia/Kolkata")

    # 18:29 UTC is 23:59 IST (Dec 3); 18:30 UTC is 00:00 IST (Dec 4)
    assert local_calendar_day(datetime(2026, 12, 3, 18, 29, tzinfo=UTC), "Asia/Kolkata") == date(
        2026, 12, 3
    )
    assert local_calendar_day(datetime(2026, 12, 3, 18, 30, tzinfo=UTC), "Asia/Kolkata") == date(
        2026, 12, 4
    )


@pytest.mark.quick
def test_dst_zones_new_york_and_london() -> None:
    # America/New_York: 2026-03-08 springs forward EST (UTC-5) -> EDT (UTC-4)
    # Winter (EST, UTC-5): 13:00 UTC = 08:00 EST (inside); 12:59 UTC = 07:59 EST (outside)
    assert not is_within_calling_hours(datetime(2026, 3, 7, 12, 59, tzinfo=UTC), "America/New_York")
    assert is_within_calling_hours(datetime(2026, 3, 7, 13, 0, tzinfo=UTC), "America/New_York")
    # Summer (EDT, UTC-4): 12:00 UTC = 08:00 EDT (inside); 23:00 UTC = 19:00 EDT (outside)
    assert is_within_calling_hours(datetime(2026, 3, 9, 12, 0, tzinfo=UTC), "America/New_York")
    assert not is_within_calling_hours(datetime(2026, 3, 9, 23, 0, tzinfo=UTC), "America/New_York")
    # Local calendar day flip in EST (04:59 UTC is previous day, 05:00 UTC is current day)
    assert local_calendar_day(datetime(2026, 1, 15, 4, 59, tzinfo=UTC), "America/New_York") == date(
        2026, 1, 14
    )
    assert local_calendar_day(datetime(2026, 1, 15, 5, 0, tzinfo=UTC), "America/New_York") == date(
        2026, 1, 15
    )

    # Europe/London: GMT in winter, BST (UTC+1) in summer (2026-03-29 .. 2026-10-25)
    assert is_within_calling_hours(datetime(2026, 1, 10, 18, 30, tzinfo=UTC), "Europe/London")
    assert not is_within_calling_hours(datetime(2026, 7, 10, 18, 30, tzinfo=UTC), "Europe/London")
    local_bst = to_customer_local(datetime(2026, 7, 10, 18, 30, tzinfo=UTC), "Europe/London")
    assert local_bst.hour == 19 and local_bst.minute == 30


@pytest.mark.quick
def test_zone_validation_and_rolling_window() -> None:
    with pytest.raises(ValueError):
        resolve_zone("Mars/Olympus_Mons")
    with pytest.raises(ValueError):
        to_customer_local(datetime(2026, 12, 3, 10, 0), "Asia/Kolkata")

    ist = timezone(timedelta(hours=5, minutes=30))
    ts = datetime(2026, 12, 10, 12, 0, tzinfo=ist)
    win = rolling_window_start(ts, days=7)
    assert win == datetime(2026, 12, 3, 6, 30, tzinfo=UTC)
