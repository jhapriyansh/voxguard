"""Deterministic Clock abstraction and IANA time-zone helpers.

Invariants upheld:
- INV-01: Library logic uses injected Clock instances rather than direct wall-clock calls.
- All datetimes accepted or returned are timezone-aware (naive datetimes raise ValueError).
- Uses stdlib zoneinfo backed by pinned tzdata for DST-accurate local-time conversions.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from datetime import time as dt_time
from typing import Protocol
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


class Clock(Protocol):
    """Protocol for injectable deterministic or system clocks."""

    def now_utc(self) -> datetime:
        """Return the current timezone-aware UTC datetime."""
        ...

    def monotonic(self) -> float:
        """Return monotonic elapsed seconds for timeout/window tracking."""
        ...


@dataclass(frozen=True, slots=True)
class SystemClock:
    """Production clock backed by OS UTC wall clock and monotonic timer."""

    def now_utc(self) -> datetime:
        """Return current system UTC time."""
        return datetime.now(UTC)

    def monotonic(self) -> float:
        """Return OS monotonic seconds."""
        return time.monotonic()


class ManualClock:
    """Deterministic controllable clock for tests, replay, and simulations."""

    __slots__ = ("_mono", "_now")

    def __init__(
        self,
        initial_utc: datetime | None = None,
        monotonic_start: float = 0.0,
    ) -> None:
        if initial_utc is None:
            self._now = datetime(2026, 12, 3, 10, 0, 0, tzinfo=UTC)
        else:
            if initial_utc.tzinfo is None or initial_utc.utcoffset() is None:
                raise ValueError("ManualClock requires a timezone-aware datetime")
            self._now = initial_utc.astimezone(UTC)
        self._mono = float(monotonic_start)

    def now_utc(self) -> datetime:
        """Return the current simulated UTC datetime."""
        return self._now

    def monotonic(self) -> float:
        """Return the current simulated monotonic seconds."""
        return self._mono

    def advance(self, seconds: float) -> datetime:
        """Advance both UTC time and monotonic counter by ``seconds`` (>= 0)."""
        if seconds < 0:
            raise ValueError("ManualClock.advance requires non-negative seconds")
        self._now = self._now + timedelta(seconds=seconds)
        self._mono += seconds
        return self._now

    def set_time(self, dt: datetime) -> None:
        """Set the simulated UTC datetime explicitly."""
        if dt.tzinfo is None or dt.utcoffset() is None:
            raise ValueError("ManualClock.set_time requires a timezone-aware datetime")
        self._now = dt.astimezone(UTC)


def resolve_zone(tz_name: str) -> ZoneInfo:
    """Resolve an IANA time-zone name into ZoneInfo, raising ValueError if invalid."""
    if not tz_name or not isinstance(tz_name, str):
        raise ValueError(f"Invalid IANA time zone: {tz_name!r}")
    try:
        return ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, KeyError, ValueError) as exc:
        raise ValueError(f"Unknown IANA time zone: {tz_name!r}") from exc


def to_customer_local(ts: datetime, customer_tz: str) -> datetime:
    """Convert an aware datetime into the customer's local IANA time zone."""
    if ts.tzinfo is None or ts.utcoffset() is None:
        raise ValueError("to_customer_local requires a timezone-aware datetime")
    zone = resolve_zone(customer_tz)
    return ts.astimezone(zone)


def local_calendar_day(ts: datetime, customer_tz: str) -> date:
    """Return the customer's local calendar date for ``ts``."""
    return to_customer_local(ts, customer_tz).date()


def is_within_calling_hours(
    ts: datetime,
    customer_tz: str,
    start_hour: int = 8,
    end_hour: int = 19,
    *,
    start_minute: int = 0,
    end_minute: int = 0,
) -> bool:
    """Return True if ``ts`` falls inside [start, end) in customer local time."""
    if not (0 <= start_hour <= 23 and 0 <= end_hour <= 23):
        raise ValueError("Calling hours must be in 0..23")
    if not (0 <= start_minute <= 59 and 0 <= end_minute <= 59):
        raise ValueError("Calling minutes must be in 0..59")
    local_dt = to_customer_local(ts, customer_tz)
    local_t = local_dt.timetz().replace(tzinfo=None)
    start_t = dt_time(start_hour, start_minute)
    end_t = dt_time(end_hour, end_minute)
    if start_t <= end_t:
        return start_t <= local_t < end_t
    return local_t >= start_t or local_t < end_t


def rolling_window_start(ts: datetime, days: int = 7) -> datetime:
    """Return the inclusive UTC lower bound for a rolling ``days``-day window."""
    if ts.tzinfo is None or ts.utcoffset() is None:
        raise ValueError("rolling_window_start requires a timezone-aware datetime")
    if days <= 0:
        raise ValueError("days must be positive")
    return ts.astimezone(UTC) - timedelta(days=days)
