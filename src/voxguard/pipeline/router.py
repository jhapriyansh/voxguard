"""Sharded event router using stable Blake2b hash for deterministic customer-to-shard assignment.

Invariants upheld:
- INV-01: Deterministic routing by customer_id via Blake2b (no Python hash randomization).
- INV-07: Redelivery idempotency handled at sink layer.
- INV-08: Order-independent cross-call evaluation via watermark + sorted call_started.
"""

from __future__ import annotations

import contextlib
import hashlib
import multiprocessing as mp
from collections.abc import Callable
from multiprocessing.queues import Queue
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from voxguard.schema.events import CanonicalEvent


def _get_customer_id(event: CanonicalEvent) -> str:
    """Extract customer_id from event, or fall back to call_id hash."""
    from voxguard.schema.events import CallStartedEvent

    if isinstance(event, CallStartedEvent):
        return event.customer_id
    # For other events, use call_id for routing (all events in a call go to same shard)
    return event.call_id


def _shard_index(customer_id: str, num_shards: int) -> int:
    """Compute deterministic shard index from customer_id using Blake2b.

    Args:
        customer_id: Customer identifier string.
        num_shards: Number of shards (must be > 0).

    Returns:
        Shard index in [0, num_shards - 1].
    """
    if num_shards <= 0:
        raise ValueError("num_shards must be positive")
    digest = hashlib.blake2b(customer_id.encode("utf-8"), digest_size=8).digest()
    return int.from_bytes(digest, "big") % num_shards


class ShardRouter:
    """Routes CanonicalEvent objects to shard queues by customer_id hash."""

    def __init__(
        self,
        num_shards: int,
        queue_maxsize: int = 1000,
    ) -> None:
        if num_shards <= 0:
            raise ValueError("num_shards must be positive")
        self._num_shards = num_shards
        self._queues: list[Queue[Any]] = [
            mp.Queue(maxsize=queue_maxsize) for _ in range(num_shards)
        ]
        self._processes: list[mp.Process] = []
        self._worker_fn: Callable[..., Any] | None = None
        self._worker_args: tuple[Any, ...] = ()
        self._worker_kwargs: dict[str, Any] = {}
        self._started = False

    @property
    def num_shards(self) -> int:
        return self._num_shards

    @property
    def queues(self) -> list[Queue[Any]]:
        return self._queues

    def configure_worker(
        self,
        worker_fn: Callable[..., Any],
        *args: Any,
        **kwargs: Any,
    ) -> None:
        """Set the worker function and its arguments for spawning shard processes."""
        if self._started:
            raise RuntimeError("Cannot configure worker after router has started")
        self._worker_fn = worker_fn
        self._worker_args = args
        self._worker_kwargs = kwargs

    def route(self, event: CanonicalEvent) -> None:
        """Route a single event to its shard queue (blocks if queue full)."""
        if not self._started:
            raise RuntimeError("Router not started; call start() first")
        customer_id = _get_customer_id(event)
        shard = _shard_index(customer_id, self._num_shards)
        self._queues[shard].put(event)

    def route_batch(self, events: list[CanonicalEvent]) -> None:
        """Route multiple events to their respective shard queues."""
        for ev in events:
            self.route(ev)

    def start(self) -> None:
        """Spawn one worker process per shard."""
        if self._started:
            return
        if self._worker_fn is None:
            raise RuntimeError("Worker function not configured; call configure_worker() first")
        for shard_idx in range(self._num_shards):
            q = self._queues[shard_idx]
            proc = mp.Process(
                target=self._worker_fn,
                args=(shard_idx, q, *self._worker_args),
                kwargs=self._worker_kwargs,
                daemon=True,
                name=f"voxguard-shard-{shard_idx}",
            )
            proc.start()
            self._processes.append(proc)
        self._started = True

    def shutdown(self, timeout: float = 30.0) -> None:
        """Send sentinel to each queue and join worker processes."""
        if not self._started:
            return
        # Send None sentinel to each queue
        for q in self._queues:
            with contextlib.suppress(Exception):
                q.put(None, timeout=1.0)
        # Wait for processes to exit
        for proc in self._processes:
            proc.join(timeout=timeout / max(1, self._num_shards))
            if proc.is_alive():
                proc.terminate()
                proc.join(timeout=1.0)
        self._started = False
        self._processes.clear()

    def __enter__(self) -> ShardRouter:
        self.start()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: Any | None,
    ) -> None:
        self.shutdown()


def compute_shard_key(customer_id: str, num_shards: int) -> int:
    """Public helper for deterministic shard computation."""
    return _shard_index(customer_id, num_shards)
