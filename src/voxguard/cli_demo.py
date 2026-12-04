"""Demo command implementation for VoxGuard CLI."""

from __future__ import annotations

import argparse
import json
import logging
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from voxguard.cli_demo_helpers import _generate_call
from voxguard.engine import EngineConfig, StreamingAuditor
from voxguard.engine.verdict import CallVerdict, Finding
from voxguard.policy.loader import load_policy_pack
from voxguard.policy.templates import compile_pack
from voxguard.timeutil import SystemClock

EXIT_OK = 0

logger = logging.getLogger(__name__)


def _verdict_to_dict(verdict: CallVerdict) -> dict[str, Any]:
    """Convert a CallVerdict to a JSON-serializable dictionary."""
    return {
        "call_id": verdict.call_id,
        "customer_id": verdict.customer_id,
        "verdict": verdict.verdict,
        "rule_verdicts": dict(verdict.rule_verdicts),
        "findings": [_finding_to_dict(f) for f in verdict.findings],
        "pack_hash": verdict.pack_hash,
        "degraded": verdict.degraded,
        "synthesized_seq": verdict.synthesized_seq,
        "event_count": verdict.event_count,
    }


def _finding_to_dict(finding: Finding) -> dict[str, Any]:
    """Convert a Finding to a JSON-serializable dictionary."""
    return {
        "rule_id": finding.rule_id,
        "rule_name": finding.rule_name,
        "rule_version": finding.rule_version,
        "severity": finding.severity,
        "kind": finding.kind,
        "status": finding.status,
        "seq": finding.seq,
        "emitted_at_event_index": finding.emitted_at_event_index,
        "evidence": finding.evidence,
        "evidence_key": finding.evidence_key,
        "pack_hash": finding.pack_hash,
        "span": finding.span,
    }


def _audit_calls(
    auditor: StreamingAuditor,
    rng: random.Random,
    base_time: datetime,
    calls: int,
    seed: int,
) -> list[dict[str, Any]]:
    """Generate and audit synthetic calls, return list of verdict dictionaries."""
    all_results = []
    for i in range(calls):
        call_seed = rng.randint(1, 2**31 - 1)
        events = _generate_call(i, call_seed, base_time)

        # Audit the call
        final_verdict = None
        for ev in events:
            findings, verdict = auditor.process_event(ev)
            if verdict is not None:
                final_verdict = verdict

        if final_verdict is None:
            for verdict in auditor.flush_all():
                if verdict.call_id == events[0].call_id:
                    final_verdict = verdict
                    break

        if final_verdict:
            logger.info(
                "  Call %d/%d: %s -> %s",
                i + 1,
                calls,
                events[0].call_id,
                final_verdict.verdict,
            )
            all_results.append(_verdict_to_dict(final_verdict))

    return all_results


def _write_summary(
    out_dir: Path,
    pack: Any,
    seed: int,
    all_results: list[dict[str, Any]],
) -> None:
    """Write demo summary JSON to output directory."""
    summary_path = Path("demo_summary.json")
    summary = {
        "total_calls": len(all_results),
        "seed": seed,
        "pack_hash": pack.pack.pack_hash,
        "calls": all_results,
    }
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    logger.info("\nSummary written to %s", summary_path)


def _print_summary_table(all_results: list[dict[str, Any]]) -> None:
    """Print the demo summary table."""
    logger.info("\n" + "=" * 80)
    logger.info("DEMO SUMMARY")
    logger.info("=" * 80)
    logger.info(
        "%-20s %-12s %-8s %-8s %-8s %-8s",
        "Call ID",
        "Verdict",
        "R-001",
        "R-002",
        "R-010",
        "R-024",
    )
    logger.info("-" * 80)
    for r in all_results:
        call_id = r["call_id"]
        verdict = r["verdict"]
        rv = r["rule_verdicts"]
        r001 = rv.get("R-001", "-")
        r002 = rv.get("R-002", "-")
        r010 = rv.get("R-010", "-")
        r024 = rv.get("R-024", "-")
        logger.info(
            "%-20s %-12s %-8s %-8s %-8s %-8s",
            call_id,
            verdict,
            r001,
            r002,
            r010,
            r024,
        )
    logger.info("=" * 80)
    logger.info("Total: %d calls audited", len(all_results))


def _run_demo(args: argparse.Namespace) -> int:
    """Run a minimal end-to-end demo: generate synthetic calls, audit them, print summary."""
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    pack_path = Path(args.pack)
    pack = compile_pack(load_policy_pack(pack_path))

    config = EngineConfig()
    auditor = StreamingAuditor(pack, clock=SystemClock(), config=config)

    # Generate synthetic calls
    random.seed(args.seed)
    rng = random.Random(args.seed)
    base_time = datetime(2026, 12, 3, 10, 0, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))

    # Generate and audit calls
    logger.info("Generating %d synthetic calls with seed %d...", args.calls, args.seed)
    all_results = _audit_calls(auditor, rng, base_time, args.calls, args.seed)

    # Write summary JSON
    summary_path = out_dir / "demo_summary.json"
    summary = {
        "total_calls": len(all_results),
        "seed": args.seed,
        "pack_hash": pack.pack.pack_hash,
        "calls": all_results,
    }
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    logger.info("\nSummary written to %s", summary_path)

    # Print summary table
    _print_summary_table(all_results)

    return 0


def add_demo_parser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Add the demo subcommand parser."""
    demo_p = subparsers.add_parser(
        "demo", help="Run a minimal end-to-end demo (generate, audit, summarize)."
    )
    demo_p.add_argument(
        "--out",
        default="out",
        help="Output directory for demo results (default: out).",
    )
    demo_p.add_argument(
        "--pack",
        default="src/voxguard/policy/packs/lending_voice_v1.yaml",
        help="Path to the YAML policy pack.",
    )
    demo_p.add_argument(
        "--calls",
        type=int,
        default=10,
        help="Number of synthetic calls to generate (default: 10).",
    )
    demo_p.add_argument(
        "--seed",
        type=int,
        default=1337,
        help="Random seed for reproducible generation (default: 1337).",
    )


def run_demo(args: argparse.Namespace) -> int:
    """Entry point for the demo subcommand."""
    return _run_demo(args)
