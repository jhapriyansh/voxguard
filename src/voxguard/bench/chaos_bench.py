"""Chaos benchmarks measuring resilience under adverse conditions."""

from __future__ import annotations

import contextlib
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from voxguard.bench.workloads import flatten_workload, generate_synthetic_workload
from voxguard.chaos import ChaosConfig, ChaosHarness
from voxguard.pipeline import run_sharded_pipeline


def _run_chaos_config(
    events: list[Any],
    chaos_cfg: ChaosConfig,
    pack_path: Path,
    num_shards: int,
) -> dict[str, int]:
    """Run a single chaos configuration."""
    harness = ChaosHarness(chaos_cfg)
    chaotic_events = harness.apply(events)

    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = Path(f.name)

    try:
        stats = run_sharded_pipeline(
            events=chaotic_events,
            db_path=db_path,
            pack_path=pack_path,
            num_shards=num_shards,
        )
        return {
            "calls_processed": stats["calls"],
            "findings_written": stats["findings"],
        }
    finally:
        import os

        with contextlib.suppress(OSError):
            os.unlink(db_path)


_CHAOS_CONFIGS: tuple[tuple[str, Callable[[int], ChaosConfig]], ...] = (
    ("duplicates_10pct", lambda s: ChaosConfig(duplicate_rate=0.1, seed=s)),
    ("duplicates_30pct", lambda s: ChaosConfig(duplicate_rate=0.3, seed=s)),
    ("reorder_window_4", lambda s: ChaosConfig(reorder_window=4, seed=s)),
    ("reorder_window_16", lambda s: ChaosConfig(reorder_window=16, seed=s)),
    ("drops_5pct", lambda s: ChaosConfig(drop_rate=0.05, seed=s)),
    ("drops_10pct", lambda s: ChaosConfig(drop_rate=0.1, seed=s)),
    (
        "combined_light",
        lambda s: ChaosConfig(duplicate_rate=0.1, reorder_window=4, drop_rate=0.05, seed=s),
    ),
    (
        "combined_heavy",
        lambda s: ChaosConfig(duplicate_rate=0.3, reorder_window=16, drop_rate=0.1, seed=s),
    ),
)


def run_chaos_benchmarks(
    config: Any,
    environment: Any,
) -> dict[str, Any]:
    """Run chaos benchmarks with duplicates, reorder, drops."""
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

        for name, cfg_factory in _CHAOS_CONFIGS:
            chaos_cfg = cfg_factory(seed)
            seed_results[name] = _run_chaos_config(events, chaos_cfg, pack_path, 4)

        results[f"seed_{seed}"] = seed_results

    return results
