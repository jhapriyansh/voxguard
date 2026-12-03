"""Shared helpers for adapting external transcript formats into canonical events.

Invariants upheld:
- Synthesized sequences start at 0 and step contiguously without gaps.
- Missing metadata defaults deterministically without wall-clock calls.
- Malformed JSON inside tool arguments never crashes the adapter.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

DEFAULT_START_TS = "2026-01-01T09:00:00.000+00:00"


def coerce_ts(raw_ts: object, seq: int, base_ts: datetime) -> str:
    """Return an RFC 3339 string from raw_ts or synthesize deterministically from base_ts."""
    if isinstance(raw_ts, str) and raw_ts.strip():
        return raw_ts
    stepped = base_ts + timedelta(seconds=seq)
    return stepped.isoformat(timespec="milliseconds")


def parse_base_ts(metadata: dict[str, object]) -> datetime:
    """Parse start_ts from metadata or return deterministic UTC epoch."""
    raw = metadata.get("start_ts") or metadata.get("ts")
    if isinstance(raw, str) and raw.strip():
        norm = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
        try:
            dt = datetime.fromisoformat(norm)
            if dt.tzinfo is not None:
                return dt
        except ValueError:
            pass
    return datetime.fromisoformat(DEFAULT_START_TS)


def coerce_object(raw: object) -> dict[str, object]:
    """Coerce a dict or JSON-encoded string into a dict safely."""
    if isinstance(raw, dict):
        return {str(k): v for k, v in raw.items()}
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
        except ValueError:
            return {"raw_text": raw}
        if isinstance(parsed, dict):
            return {str(k): v for k, v in parsed.items()}
        return {"value": parsed}
    if raw is None:
        return {}
    return {"value": raw}


def build_call_started_dict(
    call_id: str,
    metadata: dict[str, object],
    ts_raw: str,
) -> dict[str, object]:
    """Construct a canonical call_started dict from optional transcript metadata."""
    raw_crm = metadata.get("crm")
    crm_in = raw_crm if isinstance(raw_crm, dict) else {}
    raw_flags = metadata.get("flags")
    flags_in = raw_flags if isinstance(raw_flags, dict) else {}
    return {
        "schema_version": 1,
        "call_id": call_id,
        "seq": 0,
        "ts": ts_raw,
        "type": "call_started",
        "customer_id": str(metadata.get("customer_id", f"cust-{call_id}")),
        "loan_id": str(metadata.get("loan_id", f"loan-{call_id}")),
        "campaign": str(metadata.get("campaign", "imported_transcript")),
        "agent_version": str(metadata.get("agent_version", "external")),
        "customer_tz": str(metadata.get("customer_tz", "Asia/Kolkata")),
        "preferred_language": str(metadata.get("preferred_language", "en-IN")),
        "crm": {
            "emi_amount": float(crm_in.get("emi_amount", 0.0)),
            "due_amount": float(crm_in.get("due_amount", 0.0)),
            "min_payable": float(crm_in.get("min_payable", 0.0)),
            "late_fee": float(crm_in.get("late_fee", 0.0)),
            "total_outstanding": float(crm_in.get("total_outstanding", 0.0)),
            "overdue_days": int(crm_in.get("overdue_days", 0)),
            "due_date": str(crm_in.get("due_date", "2026-01-01")),
        },
        "flags": {
            "dnc": bool(flags_in.get("dnc", False)),
            "hardship": bool(flags_in.get("hardship", False)),
            "dispute_open": bool(flags_in.get("dispute_open", False)),
            "person_confirmed": bool(flags_in.get("person_confirmed", True)),
        },
    }


def build_call_ended_dict(
    call_id: str,
    seq: int,
    ts_raw: str,
    reason: str = "completed",
) -> dict[str, object]:
    """Construct a canonical call_ended dict for adapted transcripts."""
    return {
        "schema_version": 1,
        "call_id": call_id,
        "seq": seq,
        "ts": ts_raw,
        "type": "call_ended",
        "reason": reason,
    }


def ensure_utc_iso(dt: datetime) -> str:
    """Format a datetime as UTC RFC 3339 with millisecond precision."""
    return dt.astimezone(UTC).isoformat(timespec="milliseconds")
