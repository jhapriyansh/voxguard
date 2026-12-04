"""Audit command implementation for VoxGuard CLI."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from voxguard.engine import EngineConfig, StreamingAuditor
from voxguard.engine.reorder import ReorderConfig
from voxguard.engine.verdict import CallVerdict, Finding
from voxguard.policy.loader import load_policy_pack
from voxguard.policy.templates import compile_pack
from voxguard.schema.builders import ValidationConfig
from voxguard.schema.events import CanonicalEvent
from voxguard.schema.validation import parse_event_dict
from voxguard.timeutil import SystemClock

EXIT_OK = 0
EXIT_INTERNAL = 1
EXIT_INVALID_INPUT = 2
EXIT_POLICY_LINT = 3
EXIT_INVARIANT = 4


def _run_audit(args: argparse.Namespace) -> int:
    input_path = Path(args.input)
    pack_path = Path(args.pack)
    repo_root = Path(args.repo_root) if args.repo_root else Path.cwd()

    # Collect input files
    input_files = _collect_input_files(input_path)
    if not input_files:
        sys.stderr.write(f"Error: input path does not exist or no files found: {input_path}\n")
        return EXIT_INVALID_INPUT

    # Load policy pack
    pack = compile_pack(load_policy_pack(pack_path))

    # Create auditor
    reorder_cfg = pack.reorder_config if hasattr(pack, "reorder_config") else ReorderConfig()
    config = EngineConfig(reorder=reorder_cfg)
    auditor = StreamingAuditor(pack, clock=SystemClock(), config=config)

    # Process each file
    all_results: list[dict[str, Any]] = []
    for filepath in input_files:
        try:
            all_results.append(_process_file(filepath, auditor, repo_root))
        except ValueError as e:
            sys.stderr.write(f"Error loading {filepath}: {e}\n")
            return EXIT_INVALID_INPUT

    # Output results
    if args.output:
        output_path = Path(args.output)
        output_path.write_text(json.dumps(all_results, indent=2), encoding="utf-8")
    else:
        sys.stdout.write(json.dumps(all_results, indent=2) + "\n")

    return EXIT_OK


def _collect_input_files(input_path: Path) -> list[Path]:
    """Collect input JSONL/JSON files from a path."""
    input_files: list[Path] = []
    if input_path.is_file():
        input_files.append(input_path)
    elif input_path.is_dir():
        input_files.extend(sorted(input_path.glob("*.jsonl")))
        input_files.extend(sorted(input_path.glob("*.json")))
    return input_files


def _process_file(filepath: Path, auditor: StreamingAuditor, repo_root: Path) -> dict[str, Any]:
    """Process a single file and return call results."""
    events = _load_events_from_file(filepath, repo_root)

    # Group events by call_id
    calls: dict[str, list[CanonicalEvent]] = {}
    for ev in events:
        calls.setdefault(ev.call_id, []).append(ev)

    # Sort events within each call by seq
    for call_events in calls.values():
        call_events.sort(key=lambda e: e.seq)

    # Process each call
    call_results = []
    for call_id, call_events in calls.items():
        final_verdict = None
        for ev in call_events:
            findings, verdict = auditor.process_event(ev)
            if verdict is not None:
                final_verdict = verdict
        if final_verdict is None:
            for verdict in auditor.flush_all():
                if verdict.call_id == call_id:
                    final_verdict = verdict
                    break
        if final_verdict is not None:
            call_results.append(_verdict_to_dict(final_verdict))

    return {"file": str(filepath), "calls": call_results}


def _load_events_from_file(filepath: Path, repo_root: Path) -> list[CanonicalEvent]:
    """Load and parse events from a canonical JSONL file or fixture JSON."""
    from datetime import UTC, datetime

    cfg = ValidationConfig(reference_now=datetime(2026, 12, 4, 0, 0, tzinfo=UTC))
    events: list[CanonicalEvent] = []
    with filepath.open("r", encoding="utf-8") as f:
        content = f.read().strip()

    # Try to parse as fixture format (JSON object with "events" array)
    try:
        data = json.loads(content)
        if isinstance(data, dict) and "events" in data:
            for line_num, raw in enumerate(data["events"], 1):
                vr = parse_event_dict(raw, config=cfg)
                if not vr.ok or vr.event is None:
                    err = vr.dead_letter.error_detail if vr.dead_letter else "unknown error"
                    raise ValueError(f"{filepath}: event {line_num}: validation failed: {err}")
                events.append(vr.event)
            return events
    except json.JSONDecodeError:
        pass

    # Parse as JSONL (one event per line)
    for line_num, line in enumerate(content.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            raw = json.loads(line)
        except json.JSONDecodeError as e:
            raise ValueError(f"{filepath}:{line_num}: invalid JSON: {e}") from e
        vr = parse_event_dict(raw, config=cfg)
        if not vr.ok or vr.event is None:
            err = vr.dead_letter.error_detail if vr.dead_letter else "unknown error"
            raise ValueError(f"{filepath}:{line_num}: validation failed: {err}")
        events.append(vr.event)
    return events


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


def run_audit(args: argparse.Namespace) -> int:
    return _run_audit(args)
