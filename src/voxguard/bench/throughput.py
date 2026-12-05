"""Throughput benchmarks for VoxGuard sharded pipeline."""

from __future__ import annotations

import contextlib
import time
from pathlib import Path
from typing import Any

from voxguard.bench.workloads import flatten_workload, generate_synthetic_workload
from voxguard.pipeline import run_sharded_pipeline


def _run_shard_throughput(
    events: list[Any],
    num_shards: int,
    pack_path: Path,
    num_calls: int,
) -> dict[str, float]:
    """Measure throughput for a single shard configuration."""
    import tempfile

    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = Path(f.name)

    try:
        start = time.perf_counter()
        stats = run_sharded_pipeline(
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

    calls_per_sec = num_calls / elapsed if elapsed > 0 else 0
    events_per_sec = len(events) / elapsed if elapsed > 0 else 0

    return {
        "elapsed_seconds": elapsed,
        "calls_processed": stats["calls"],
        "findings_written": stats["findings"],
        "calls_per_second": calls_per_sec,
        "events_per_second": events_per_sec,
    }


def run_throughput_benchmarks(
    config: Any,
    environment: Any,
) -> dict[str, Any]:
    """Run throughput benchmarks for 1, 2, 4, 8 shards on 100,000-call workload."""
    results: dict[str, Any] = {}
    pack_path = Path("src/voxguard/policy/packs/lending_voice_v1.yaml")

    for seed in config.seeds:
        calls = generate_synthetic_workload(
            num_calls=config.num_calls,
            seed=seed,
            events_per_call=10,
        )
        events = flatten_workload(calls)

        seed_results: dict[str, Any] = {}
        for num_shards in config.num_shards_list:
            seed_results[str(num_shards)] = _run_shard_throughput(
                events, num_shards, pack_path, config.num_calls
            )

        results[f"seed_{seed}"] = seed_results

    # Compute aggregate statistics
    aggregate: dict[str, Any] = {}
    for num_shards in config.num_shards_list:
        shard_key = str(num_shards)
        calls_per_sec = [results[f"seed_{s}"][shard_key]["calls_per_second"] for s in config.seeds]
        events_per_sec = [
            results[f"seed_{s}"][shard_key]["events_per_second"] for s in config.seeds
        ]

        aggregate[str(num_shards)] = {
            "calls_per_second": {
                "mean": sum(calls_per_sec) / len(calls_per_sec),
                "min": min(calls_per_sec),
                "max": max(calls_per_sec),
            },
            "events_per_second": {
                "mean": sum(events_per_sec) / len(events_per_sec),
                "min": min(events_per_sec),
                "max": max(events_per_sec),
            },
        }

    # Headroom factor vs 100k calls/day (1.16 calls/s avg, 46 events/s avg, 460 10x peak)
    results = {
        "aggregate": aggregate,
        "headroom": {
            "target_calls_per_day": 100_000,
            "target_avg_calls_per_sec": 100_000 / 86400,
            "target_10x_peak_calls_per_sec": 100_000 / 8640,
            "target_avg_events_per_sec": 46,
            "target_10x_peak_events_per_sec": 460,
        },
    }
    return results
