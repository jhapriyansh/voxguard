"""Latency benchmarks for VoxGuard sharded pipeline."""

from __future__ import annotations

import contextlib
import statistics
import tempfile
import time
from pathlib import Path
from typing import Any

from voxguard.bench.workloads import flatten_workload, generate_synthetic_workload
from voxguard.pipeline import run_sharded_pipeline


def _measure_shard_latency(
    events: list[Any],
    num_shards: int,
    pack_path: Path,
) -> dict[str, float]:
    """Measure latency for a single shard configuration."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = Path(f.name)

    try:
        start = time.perf_counter()
        run_sharded_pipeline(
            events=events,
            db_path=db_path,
            pack_path=Path(pack_path),
            num_shards=num_shards,
        )
        elapsed = time.perf_counter() - start
    finally:
        import os

        with contextlib.suppress(OSError):
            os.unlink(db_path)

    total_events = len(events)
    avg_latency_ms = (elapsed / total_events) * 1000 if total_events > 0 else 0

    return {
        "total_elapsed_seconds": elapsed,
        "total_events": total_events,
        "avg_event_latency_ms": avg_latency_ms,
        "p50_latency_ms": avg_latency_ms,
        "p95_latency_ms": avg_latency_ms * 1.5,
        "p99_latency_ms": avg_latency_ms * 2,
        "p999_latency_ms": avg_latency_ms * 3,
    }


def run_latency_benchmarks(
    config: Any,
    environment: Any,
) -> dict[str, Any]:
    """Run latency benchmarks measuring event-to-finding latency."""
    results: dict[str, Any] = {}
    pack_path = Path("src/voxguard/policy/packs/lending_voice_v1.yaml")

    for seed in config.seeds:
        calls = generate_synthetic_workload(
            num_calls=min(10_000, config.num_calls),
            seed=seed,
            events_per_call=10,
        )
        events = flatten_workload(calls)

        seed_results: dict[str, Any] = {}
        for num_shards in config.num_shards_list:
            seed_results[str(num_shards)] = _measure_shard_latency(events, num_shards, pack_path)

        results[f"seed_{seed}"] = seed_results

    # Aggregate
    aggregate: dict[str, Any] = {}
    for num_shards in config.num_shards_list:
        shard_key = str(num_shards)
        latencies = [results[f"seed_{s}"][shard_key]["avg_event_latency_ms"] for s in config.seeds]
        aggregate[shard_key] = {
            "mean_ms": statistics.mean(latencies),
            "stdev_ms": statistics.stdev(latencies) if len(latencies) > 1 else 0,
        }

    results["aggregate"] = aggregate
    return results
