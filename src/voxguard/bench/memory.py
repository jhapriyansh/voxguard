"""Memory footprint benchmarks using tracemalloc."""

from __future__ import annotations

import contextlib
import tracemalloc
from pathlib import Path
from typing import Any

from voxguard.bench.workloads import flatten_workload, generate_synthetic_workload
from voxguard.pipeline import run_sharded_pipeline
from voxguard.policy import compile_pack, load_policy_pack


def run_memory_benchmarks(
    config: Any,
    environment: Any,
) -> dict[str, Any]:
    """Run memory footprint benchmarks."""
    results: dict[str, Any] = {}

    compile_pack(load_policy_pack(Path(Path("src/voxguard/policy/packs/lending_voice_v1.yaml"))))

    # Test with 10,000 concurrent calls
    calls = generate_synthetic_workload(
        num_calls=10_000,
        seed=0,
        events_per_call=10,
    )
    events = flatten_workload(calls)

    import tempfile

    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = Path(f.name)

    try:
        tracemalloc.start()
        snapshot1 = tracemalloc.take_snapshot()

        stats = run_sharded_pipeline(
            events=events,
            db_path=Path(db_path),
            pack_path=Path("src/voxguard/policy/packs/lending_voice_v1.yaml"),
            num_shards=4,
        )

        snapshot2 = tracemalloc.take_snapshot()
        tracemalloc.stop()

        top_stats = snapshot2.compare_to(snapshot1, "lineno")[:10]
        peak_mb = sum(stat.size_diff for stat in top_stats if stat.size_diff > 0) / (1024 * 1024)

        results["bytes_per_active_call"] = (
            peak_mb * 1024 * 1024 / 10_000 if stats["calls"] > 0 else 0
        )
        results["peak_rss_mb"] = peak_mb
        results["calls_processed"] = stats["calls"]
        results["findings_written"] = stats["findings"]
    finally:
        import os

        with contextlib.suppress(OSError):
            os.unlink(db_path)

    return results
