"""Benchmark runner and environment capture for VoxGuard compliance monitoring.

Captures real environment metadata and runs benchmarks writing JSON outputs to docs/benchmarks/.
"""

from __future__ import annotations

from voxguard.bench.runner import (
    BenchmarkConfig,
    BenchmarkResult,
    BenchmarkRunner,
    run_benchmarks,
)

__all__ = [
    "BenchmarkConfig",
    "BenchmarkResult",
    "BenchmarkRunner",
    "run_benchmarks",
]
