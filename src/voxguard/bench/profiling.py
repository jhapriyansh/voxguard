"""Profiling benchmarks with cProfile optimization analysis."""

from __future__ import annotations

import contextlib
import cProfile
import io
import pstats
from pathlib import Path
from typing import Any

from voxguard.bench.workloads import flatten_workload, generate_synthetic_workload
from voxguard.pipeline import run_sharded_pipeline


def run_profiling_benchmarks(
    config: Any,
    environment: Any,
) -> dict[str, Any]:
    """Run profiling benchmarks and identify top hotspots."""
    results: dict[str, Any] = {}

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
        profiler = cProfile.Profile()
        profiler.enable()

        run_sharded_pipeline(
            events=events,
            db_path=Path(db_path),
            pack_path=Path("src/voxguard/policy/packs/lending_voice_v1.yaml"),
            num_shards=4,
        )

        profiler.disable()

        # Get top 20 functions by cumulative time
        s = io.StringIO()
        ps = pstats.Stats(profiler, stream=s).sort_stats("cumulative")
        ps.print_stats(20)
        results["top_20_cumulative"] = s.getvalue()

        # Get top 20 by internal time
        s2 = io.StringIO()
        ps2 = pstats.Stats(profiler, stream=s2).sort_stats("time")
        ps2.print_stats(20)
        results["top_20_internal"] = s2.getvalue()

        # Record before/after optimization notes
        results["optimization_notes"] = {
            "precompiled_regexes": "All detectors use precompiled patterns",
            "avoided_allocations": "Dataclasses with slots, frozen=True",
            "optional_orjson": "Not used - stdlib json only",
        }
    finally:
        import os

        with contextlib.suppress(OSError):
            os.unlink(db_path)

    return results
