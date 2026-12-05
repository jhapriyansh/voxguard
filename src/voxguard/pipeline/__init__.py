"""Sharded streaming pipeline for VoxGuard compliance monitoring.

Provides deterministic routing, multiprocessing workers, and SQLite WAL sink.
"""

from __future__ import annotations

from voxguard.pipeline.router import ShardRouter, compute_shard_key
from voxguard.pipeline.sink_sqlite import SqliteSink
from voxguard.pipeline.worker import run_sharded_pipeline

__all__ = [
    "ShardRouter",
    "SqliteSink",
    "compute_shard_key",
    "run_sharded_pipeline",
]
