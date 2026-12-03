"""Bounded per-call sequence reorder buffer and deduplication.

Invariants upheld:
- INV-02: Events reordered within [max_events, max_wait_seconds] emit identically in seq order.
- INV-03: Identical duplicate (call_id, seq) events are idempotently ignored.
- Conflicting duplicate (same seq, different body_digest) keeps the first and flags conflict.
"""

from __future__ import annotations

from dataclasses import dataclass

from voxguard.schema.events import CanonicalEvent


@dataclass(frozen=True, slots=True)
class ReorderConfig:
    """Bounds on out-of-order buffering per call."""

    max_events: int = 64
    max_wait_seconds: float = 30.0


@dataclass(frozen=True, slots=True)
class PushResult:
    """Outcome of pushing one event into ReorderBuffer."""

    ready: tuple[CanonicalEvent, ...]
    duplicate: bool
    conflict: bool
    gaps: tuple[tuple[int, int], ...]
    late_after_gap: bool


class ReorderBuffer:
    """Bounded per-call reorder window and sequence deduplicator."""

    __slots__ = ("_cfg", "_next_seq", "_pending", "_seen_digests")

    def __init__(self, config: ReorderConfig | None = None) -> None:
        self._cfg = config or ReorderConfig()
        self._next_seq = 0
        self._pending: dict[int, tuple[CanonicalEvent, float]] = {}
        self._seen_digests: dict[int, str] = {}

    @property
    def pending_count(self) -> int:
        """Number of out-of-order events currently buffered."""
        return len(self._pending)

    @property
    def next_expected_seq(self) -> int:
        """Next contiguous sequence number expected."""
        return self._next_seq

    def _drain_contiguous(self, ready: list[CanonicalEvent]) -> None:
        while self._next_seq in self._pending:
            ev, _ = self._pending.pop(self._next_seq)
            ready.append(ev)
            self._next_seq += 1

    def _expire_window(self, now_mono: float, ready: list[CanonicalEvent]) -> list[tuple[int, int]]:
        gaps: list[tuple[int, int]] = []
        while self._pending:
            earliest_seq = min(self._pending)
            oldest_mono = min(mono for _, mono in self._pending.values())
            over_count = len(self._pending) > self._cfg.max_events
            over_time = (now_mono - oldest_mono) >= self._cfg.max_wait_seconds
            if not (over_count or over_time):
                break
            if earliest_seq > self._next_seq:
                gaps.append((self._next_seq, earliest_seq - 1))
                self._next_seq = earliest_seq
            self._drain_contiguous(ready)
        return gaps

    def push(self, event: CanonicalEvent, now_mono: float) -> PushResult:
        """Buffer an event, deduplicate by seq, and emit contiguous/expired events."""
        seq = event.seq
        prev_digest = self._seen_digests.get(seq)
        if prev_digest is not None:
            if prev_digest == event.body_digest:
                return PushResult(
                    ready=(), duplicate=True, conflict=False, gaps=(), late_after_gap=False
                )
            return PushResult(
                ready=(), duplicate=True, conflict=True, gaps=(), late_after_gap=False
            )

        self._seen_digests[seq] = event.body_digest
        if seq < self._next_seq:
            return PushResult(
                ready=(), duplicate=False, conflict=False, gaps=(), late_after_gap=True
            )

        self._pending[seq] = (event, now_mono)
        ready: list[CanonicalEvent] = []
        self._drain_contiguous(ready)
        gaps = self._expire_window(now_mono, ready)
        return PushResult(
            ready=tuple(ready),
            duplicate=False,
            conflict=False,
            gaps=tuple(gaps),
            late_after_gap=False,
        )

    def poll_expired(
        self, now_mono: float
    ) -> tuple[tuple[CanonicalEvent, ...], tuple[tuple[int, int], ...]]:
        """Expire buffered events whose wait time exceeded max_wait_seconds."""
        ready: list[CanonicalEvent] = []
        gaps = self._expire_window(now_mono, ready)
        return tuple(ready), tuple(gaps)

    def flush_all(self) -> tuple[tuple[CanonicalEvent, ...], tuple[tuple[int, int], ...]]:
        """Declare any remaining gaps and drain all buffered events in seq order."""
        ready: list[CanonicalEvent] = []
        gaps: list[tuple[int, int]] = []
        while self._pending:
            earliest_seq = min(self._pending)
            if earliest_seq > self._next_seq:
                gaps.append((self._next_seq, earliest_seq - 1))
                self._next_seq = earliest_seq
            self._drain_contiguous(ready)
        return tuple(ready), tuple(gaps)
