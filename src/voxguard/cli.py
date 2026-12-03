"""Command-line interface for VoxGuard.

Invariants upheld:
- Deterministic exit codes: 0 success, 1 internal error, 2 invalid input,
  3 policy lint failure, 4 invariant failure.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from voxguard import __version__


def build_parser() -> argparse.ArgumentParser:
    """Build the top-level VoxGuard CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="voxguard",
        description="Deterministic, fail-closed streaming compliance auditor for AI voice agents.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"voxguard {__version__}",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the VoxGuard CLI and return a deterministic exit code."""
    parser = build_parser()
    parser.parse_args(list(argv) if argv is not None else None)
    return 0
