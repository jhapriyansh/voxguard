"""Shard worker process for the VoxGuard streaming pipeline.

Each worker runs a StreamingAuditor for its assigned shard and writes
findings/verdicts to the SQLite sink. Communicates via multiprocessing.Queue.
"""

from __future__ import annotations

from multiprocessing.queues import Queue
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from voxguard.engine import EngineConfig, StreamingAuditor
from voxguard.pipeline.sink_sqlite import SqliteSink
from voxguard.policy import compile_pack, load_policy_pack
from voxguard.policy.templates import CompiledPack
from voxguard.schema.events import (
    CallEndedEvent,
    CallStartedEvent,
    CanonicalEvent,
    ToolCallEvent,
    ToolResultEvent,
    TransferEvent,
    TurnEvent,
)

if TYPE_CHECKING:
    from voxguard.timeutil import Clock

SENTINEL = None


def _is_canonical_event(event: Any) -> bool:
    """Check if event is a CanonicalEvent (TypeAliasType workaround for mypy)."""
    return isinstance(
        event,
        (
            CallStartedEvent,
            TurnEvent,
            ToolCallEvent,
            ToolResultEvent,
            TransferEvent,
            CallEndedEvent,
        ),
    )


def _shard_worker(
    shard_idx: int,
    in_queue: Queue[Any],
    db_path: Path,
    pack_path: Path,
    engine_config: EngineConfig,
    clock: Clock | None = None,
    run_id: str = "",
    seed: int = 0,
    extra_config: MappingProxyType[str, Any] | dict[str, Any] | None = None,
) -> None:
    """Main worker loop for a single shard."""
    sink = SqliteSink(db_path)
    try:
        pack, auditor = _init_worker(pack_path, engine_config, clock)
        _init_run_metadata(sink, run_id, pack, seed, extra_config)
        calls_processed, findings_written = _process_events(in_queue, auditor, sink)
        _flush_remaining(auditor, sink, calls_processed, findings_written)
        _finalize_run_metadata(sink, run_id, calls_processed, findings_written)
    finally:
        sink.close()


def _init_worker(
    pack_path: Path, engine_config: EngineConfig, clock: Clock | None
) -> tuple[CompiledPack, StreamingAuditor]:
    """Load pack and create auditor."""
    pack = compile_pack(load_policy_pack(pack_path))
    auditor = StreamingAuditor(pack, clock=clock, config=engine_config)
    return pack, auditor


def _init_run_metadata(
    sink: SqliteSink,
    run_id: str,
    pack: CompiledPack,
    seed: int,
    extra_config: MappingProxyType[str, Any] | dict[str, Any] | None,
) -> None:
    """Initialize run metadata if run_id provided."""
    if run_id:
        sink.create_run_metadata(
            run_id=run_id,
            pack_hash=pack.pack.pack_hash,
            pack_version=pack.pack.version,
            seed=seed,
            config=extra_config,
        )


def _process_events(
    in_queue: Queue[Any],
    auditor: StreamingAuditor,
    sink: SqliteSink,
) -> tuple[int, int]:
    """Process events from queue until sentinel."""
    calls_processed = 0
    findings_written = 0
    while True:
        try:
            event = in_queue.get()
        except (EOFError, KeyboardInterrupt):
            break
        if event is SENTINEL:
            break
        if not _is_canonical_event(event):
            continue
        findings, verdict = auditor.process_event(event)
        if findings:
            sink.write_findings(findings)
            findings_written += len(findings)
        if verdict is not None:
            sink.write_call(verdict)
            calls_processed += 1
    return calls_processed, findings_written


def _flush_remaining(
    auditor: StreamingAuditor,
    sink: SqliteSink,
    calls_processed: int,
    findings_written: int,
) -> tuple[int, int]:
    """Flush remaining calls from auditor."""
    for verdict in auditor.flush_all():
        if verdict.findings:
            sink.write_findings(verdict.findings)
            findings_written += len(verdict.findings)
        sink.write_call(verdict)
        calls_processed += 1
    return calls_processed, findings_written


def _finalize_run_metadata(
    sink: SqliteSink,
    run_id: str,
    calls_processed: int,
    findings_written: int,
) -> None:
    """Finalize run metadata if run_id provided."""
    if run_id:
        sink.finalize_run_metadata(
            run_id=run_id,
            num_calls=calls_processed,
            num_findings=findings_written,
            num_dead_letters=0,
        )


def run_sharded_pipeline(
    events: list[CanonicalEvent],
    db_path: Path,
    pack_path: Path,
    num_shards: int = 4,
    engine_config: EngineConfig | None = None,
    clock: Clock | None = None,
    run_id: str = "",
    seed: int = 0,
    queue_maxsize: int = 1000,
    extra_config: MappingProxyType[str, Any] | dict[str, Any] | None = None,
) -> dict[str, int]:
    """Run the full sharded pipeline on a list of events (for testing/single-process).

    Args:
        events: List of CanonicalEvent objects to process.
        db_path: Path to SQLite database file.
        pack_path: Path to policy pack YAML.
        num_shards: Number of shards/workers.
        engine_config: Streaming engine configuration.
        clock: Optional clock for deterministic time.
        run_id: Run identifier.
        seed: Generation seed.
        queue_maxsize: Max size of per-shard queues.
        extra_config: Additional configuration for metadata.

    Returns:
        Dictionary with calls_processed, findings_written counts.
    """
    from voxguard.pipeline.router import ShardRouter

    engine_config = engine_config or EngineConfig()

    router = ShardRouter(num_shards=num_shards, queue_maxsize=queue_maxsize)
    router.configure_worker(
        _shard_worker,
        db_path,
        pack_path,
        engine_config,
        clock,
        run_id,
        seed,
        extra_config,
    )

    with router:
        # Route all events
        for ev in events:
            router.route(ev)

    # Read back stats
    sink = SqliteSink(db_path)
    try:
        return sink.get_stats()
    finally:
        sink.close()
