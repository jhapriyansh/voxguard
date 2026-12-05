"""CLI subcommand for VoxGuard evaluation."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from voxguard.eval.harness import print_summary_table, run_evaluation, write_json_metrics

EXIT_OK = 0
EXIT_INTERNAL = 1
EXIT_INVALID_INPUT = 2


def add_eval_parser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Add the eval subcommand parser."""
    eval_p = subparsers.add_parser("eval", help="Run evaluation harness on test datasets.")
    eval_p.add_argument(
        "--pack",
        default="src/voxguard/policy/packs/lending_voice_v1.yaml",
        help="Path to the YAML policy pack.",
    )
    eval_p.add_argument(
        "--repo-root",
        default=".",
        help="Repository root used to resolve relative paths.",
    )
    eval_p.add_argument(
        "--output",
        "-o",
        default=None,
        help="Output JSON file path for metrics (default: stdout).",
    )
    eval_p.add_argument(
        "--splits",
        nargs="+",
        choices=["synthetic_test", "hard_negatives", "handwritten", "all"],
        default=["all"],
        help="Which splits to evaluate (default: all).",
    )


def run_eval(args: argparse.Namespace) -> int:
    """Run the evaluation harness."""
    repo_root = Path(args.repo_root).resolve()
    pack_path = repo_root / args.pack

    if not pack_path.exists():
        print(f"Error: Policy pack not found: {pack_path}", file=sys.stderr)
        return EXIT_INVALID_INPUT

    try:
        result = run_evaluation(pack_path, repo_root)
    except Exception as e:
        print(f"Error during evaluation: {e}", file=sys.stderr)
        import traceback

        traceback.print_exc()
        return EXIT_INTERNAL

    # Print summary table
    print_summary_table(result)

    # Write JSON output if requested
    if args.output:
        output_path = Path(args.output)
        write_json_metrics(result, output_path)
        print(f"\nMetrics written to {output_path}")

    return EXIT_OK
