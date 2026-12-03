"""Per-event-type builders and payload bounds validation for canonical v1 events.

Invariants upheld:
- Every builder validates required fields, numeric finiteness, and IANA time zones.
- Deeply nested or oversized args/result mappings are rejected cleanly before freezing.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import TypeGuard, cast
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from voxguard.schema.context import CallFlags, CrmSnapshot
from voxguard.schema.events import (
    CallEndedEvent,
    CallEndReason,
    CallStartedEvent,
    CanonicalEvent,
    SpeakerType,
    ToolCallEvent,
    ToolResultEvent,
    TransferEvent,
    TransferTarget,
    TurnEvent,
    freeze_mapping,
)

_VALID_SPEAKERS: frozenset[str] = frozenset({"agent", "customer"})
_VALID_TRANSFER_TARGETS: frozenset[str] = frozenset({"human", "queue"})
_VALID_END_REASONS: frozenset[str] = frozenset(
    {"completed", "customer_hangup", "agent_hangup", "transfer", "timeout", "error"}
)


class ValidationErrorCode(StrEnum):
    """Canonical error codes emitted for dead-lettered events."""

    INVALID_UTF8 = "DEAD_LETTER_INVALID_UTF8"
    MALFORMED_JSON = "DEAD_LETTER_MALFORMED_JSON"
    NON_FINITE_NUMBER = "DEAD_LETTER_NON_FINITE_NUMBER"
    NOT_OBJECT = "DEAD_LETTER_NOT_OBJECT"
    UNKNOWN_SCHEMA_VERSION = "DEAD_LETTER_UNKNOWN_SCHEMA_VERSION"
    INVALID_CALL_ID = "DEAD_LETTER_INVALID_CALL_ID"
    INVALID_SEQ = "DEAD_LETTER_INVALID_SEQ"
    INVALID_TIMESTAMP = "DEAD_LETTER_INVALID_TIMESTAMP"
    TIMESTAMP_SKEW = "DEAD_LETTER_TIMESTAMP_SKEW"
    UNKNOWN_TYPE = "DEAD_LETTER_UNKNOWN_TYPE"
    INVALID_PAYLOAD = "DEAD_LETTER_INVALID_PAYLOAD"
    EXCESSIVE_DEPTH = "DEAD_LETTER_EXCESSIVE_DEPTH"
    OVERSIZED_PAYLOAD = "DEAD_LETTER_OVERSIZED_PAYLOAD"


@dataclass(frozen=True, slots=True)
class ValidationConfig:
    """Configurable bounds for strict event validation."""

    max_text_chars: int = 20_000
    max_args_depth: int = 8
    max_args_bytes: int = 65_536
    max_past_skew_seconds: int = 365 * 24 * 3600
    max_future_skew_seconds: int = 300
    enforce_clock_skew: bool = False
    reference_now: datetime | None = None


@dataclass(frozen=True, slots=True)
class EventEnvelope:
    """Validated common header shared by all canonical event builders."""

    schema_version: int
    call_id: str
    seq: int
    ts: datetime
    ts_raw: str
    digest: str
    synthesized_seq: bool


def is_strict_int(value: object) -> TypeGuard[int]:
    """Return True if value is an integer and not a boolean."""
    return isinstance(value, int) and not isinstance(value, bool)


def is_finite_number(value: object) -> TypeGuard[int | float]:
    """Return True if value is a finite int or float (excluding bool)."""
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    if isinstance(value, float):
        return math.isfinite(value)
    return False


def _measure_depth(value: object, current: int = 0) -> int:
    if isinstance(value, dict):
        if not value:
            return current + 1
        return max(_measure_depth(v, current + 1) for v in value.values())
    if isinstance(value, list):
        if not value:
            return current + 1
        return max(_measure_depth(item, current + 1) for item in value)
    return current


def check_mapping_bounds(
    mapping: object,
    field_name: str,
    cfg: ValidationConfig,
) -> tuple[dict[str, object] | None, ValidationErrorCode | None, str]:
    """Validate object type, nesting depth, and serialized size cap."""
    if not isinstance(mapping, dict):
        return None, ValidationErrorCode.INVALID_PAYLOAD, f"{field_name} must be an object"
    depth = _measure_depth(mapping)
    if depth > cfg.max_args_depth:
        return (
            None,
            ValidationErrorCode.EXCESSIVE_DEPTH,
            f"{field_name} depth {depth} exceeds cap {cfg.max_args_depth}",
        )
    encoded = json.dumps(mapping, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    if len(encoded) > cfg.max_args_bytes:
        return (
            None,
            ValidationErrorCode.OVERSIZED_PAYLOAD,
            f"{field_name} size {len(encoded)} bytes exceeds cap {cfg.max_args_bytes}",
        )
    return cast(dict[str, object], mapping), None, ""


def _parse_crm(raw_crm: object) -> tuple[CrmSnapshot | None, str]:
    if not isinstance(raw_crm, dict):
        return None, "crm must be an object"
    numeric_fields = ("emi_amount", "due_amount", "min_payable", "late_fee", "total_outstanding")
    nums: dict[str, float] = {}
    for field in numeric_fields:
        val = raw_crm.get(field)
        if not is_finite_number(val) or float(val) < 0.0:
            return None, f"crm.{field} must be a non-negative finite number"
        nums[field] = float(val)
    overdue = raw_crm.get("overdue_days")
    if not is_strict_int(overdue) or overdue < 0:
        return None, "crm.overdue_days must be a non-negative integer"
    due_date = raw_crm.get("due_date")
    if not isinstance(due_date, str) or not due_date.strip():
        return None, "crm.due_date must be a non-empty string"
    return (
        CrmSnapshot(
            emi_amount=nums["emi_amount"],
            due_amount=nums["due_amount"],
            min_payable=nums["min_payable"],
            late_fee=nums["late_fee"],
            total_outstanding=nums["total_outstanding"],
            overdue_days=overdue,
            due_date=due_date,
        ),
        "",
    )


def _parse_flags(raw_flags: object) -> tuple[CallFlags | None, str]:
    if not isinstance(raw_flags, dict):
        return None, "flags must be an object"
    parsed: dict[str, bool] = {}
    for field in ("dnc", "hardship", "dispute_open", "person_confirmed"):
        val = raw_flags.get(field, False)
        if not isinstance(val, bool):
            return None, f"flags.{field} must be a boolean"
        parsed[field] = val
    return CallFlags(**parsed), ""


def build_call_started(
    obj: dict[str, object], env: EventEnvelope
) -> tuple[CallStartedEvent | None, ValidationErrorCode | None, str]:
    """Validate and construct a CallStartedEvent."""
    str_fields = (
        "customer_id",
        "loan_id",
        "campaign",
        "agent_version",
        "customer_tz",
        "preferred_language",
    )
    strs: dict[str, str] = {}
    for field in str_fields:
        val = obj.get(field)
        if not isinstance(val, str) or not val.strip():
            return (
                None,
                ValidationErrorCode.INVALID_PAYLOAD,
                f"call_started.{field} must be non-empty",
            )
        strs[field] = val
    try:
        ZoneInfo(strs["customer_tz"])
    except (ZoneInfoNotFoundError, KeyError, ValueError):
        return (
            None,
            ValidationErrorCode.INVALID_PAYLOAD,
            f"Unknown IANA timezone {strs['customer_tz']!r}",
        )
    crm, crm_err = _parse_crm(obj.get("crm"))
    if crm is None:
        return None, ValidationErrorCode.INVALID_PAYLOAD, crm_err
    flags, flags_err = _parse_flags(obj.get("flags"))
    if flags is None:
        return None, ValidationErrorCode.INVALID_PAYLOAD, flags_err
    return (
        CallStartedEvent(
            schema_version=env.schema_version,
            call_id=env.call_id,
            seq=env.seq,
            ts=env.ts,
            ts_raw=env.ts_raw,
            customer_id=strs["customer_id"],
            loan_id=strs["loan_id"],
            campaign=strs["campaign"],
            agent_version=strs["agent_version"],
            customer_tz=strs["customer_tz"],
            preferred_language=strs["preferred_language"],
            crm=crm,
            flags=flags,
            body_digest=env.digest,
            synthesized_seq=env.synthesized_seq,
        ),
        None,
        "",
    )


def build_turn(
    obj: dict[str, object], env: EventEnvelope, cfg: ValidationConfig
) -> tuple[TurnEvent | None, ValidationErrorCode | None, str]:
    """Validate and construct a TurnEvent, truncating oversized text safely."""
    speaker = obj.get("speaker")
    if not isinstance(speaker, str) or speaker not in _VALID_SPEAKERS:
        return None, ValidationErrorCode.INVALID_PAYLOAD, "turn.speaker must be agent or customer"
    text = obj.get("text")
    if not isinstance(text, str):
        return None, ValidationErrorCode.INVALID_PAYLOAD, "turn.text must be a string"
    truncated = len(text) > cfg.max_text_chars
    if truncated:
        text = text[: cfg.max_text_chars]
    lang = obj.get("lang")
    if lang is not None and (not isinstance(lang, str) or not lang.strip()):
        return None, ValidationErrorCode.INVALID_PAYLOAD, "turn.lang must be non-empty"
    asr = obj.get("asr_confidence")
    asr_val: float | None = None
    if asr is not None:
        if not is_finite_number(asr) or not (0.0 <= float(asr) <= 1.0):
            return None, ValidationErrorCode.INVALID_PAYLOAD, "turn.asr_confidence must be in [0,1]"
        asr_val = float(asr)
    return (
        TurnEvent(
            schema_version=env.schema_version,
            call_id=env.call_id,
            seq=env.seq,
            ts=env.ts,
            ts_raw=env.ts_raw,
            speaker=cast(SpeakerType, speaker),
            text=text,
            body_digest=env.digest,
            lang=lang,
            asr_confidence=asr_val,
            text_truncated=truncated,
            synthesized_seq=env.synthesized_seq,
        ),
        None,
        "",
    )


def build_tool_call(
    obj: dict[str, object], env: EventEnvelope, cfg: ValidationConfig
) -> tuple[ToolCallEvent | None, ValidationErrorCode | None, str]:
    """Validate and construct a ToolCallEvent."""
    tool_name = obj.get("tool_name")
    call_ref = obj.get("call_ref")
    if not isinstance(tool_name, str) or not tool_name.strip():
        return None, ValidationErrorCode.INVALID_PAYLOAD, "tool_call.tool_name must be non-empty"
    if not isinstance(call_ref, str) or not call_ref.strip():
        return None, ValidationErrorCode.INVALID_PAYLOAD, "tool_call.call_ref must be non-empty"
    args_dict, err_code, err_detail = check_mapping_bounds(obj.get("args"), "args", cfg)
    if args_dict is None:
        return None, err_code, err_detail
    return (
        ToolCallEvent(
            schema_version=env.schema_version,
            call_id=env.call_id,
            seq=env.seq,
            ts=env.ts,
            ts_raw=env.ts_raw,
            tool_name=tool_name,
            call_ref=call_ref,
            args=freeze_mapping(args_dict),
            body_digest=env.digest,
            synthesized_seq=env.synthesized_seq,
        ),
        None,
        "",
    )


def build_tool_result(
    obj: dict[str, object], env: EventEnvelope, cfg: ValidationConfig
) -> tuple[ToolResultEvent | None, ValidationErrorCode | None, str]:
    """Validate and construct a ToolResultEvent."""
    call_ref = obj.get("call_ref")
    ok_val = obj.get("ok")
    if not isinstance(call_ref, str) or not call_ref.strip():
        return None, ValidationErrorCode.INVALID_PAYLOAD, "tool_result.call_ref must be non-empty"
    if not isinstance(ok_val, bool):
        return None, ValidationErrorCode.INVALID_PAYLOAD, "tool_result.ok must be a boolean"
    result_dict, err_code, err_detail = check_mapping_bounds(obj.get("result"), "result", cfg)
    if result_dict is None:
        return None, err_code, err_detail
    return (
        ToolResultEvent(
            schema_version=env.schema_version,
            call_id=env.call_id,
            seq=env.seq,
            ts=env.ts,
            ts_raw=env.ts_raw,
            call_ref=call_ref,
            ok=ok_val,
            result=freeze_mapping(result_dict),
            body_digest=env.digest,
            synthesized_seq=env.synthesized_seq,
        ),
        None,
        "",
    )


def build_transfer_or_end(
    event_type: str, obj: dict[str, object], env: EventEnvelope
) -> tuple[CanonicalEvent | None, ValidationErrorCode | None, str]:
    """Validate and construct a TransferEvent or CallEndedEvent."""
    reason = obj.get("reason")
    if event_type == "transfer":
        target = obj.get("target")
        if not isinstance(target, str) or target not in _VALID_TRANSFER_TARGETS:
            return None, ValidationErrorCode.INVALID_PAYLOAD, "transfer.target must be human/queue"
        if not isinstance(reason, str) or not reason.strip():
            return None, ValidationErrorCode.INVALID_PAYLOAD, "transfer.reason must be non-empty"
        return (
            TransferEvent(
                schema_version=env.schema_version,
                call_id=env.call_id,
                seq=env.seq,
                ts=env.ts,
                ts_raw=env.ts_raw,
                target=cast(TransferTarget, target),
                reason=reason,
                body_digest=env.digest,
                synthesized_seq=env.synthesized_seq,
            ),
            None,
            "",
        )
    if not isinstance(reason, str) or reason not in _VALID_END_REASONS:
        return (
            None,
            ValidationErrorCode.INVALID_PAYLOAD,
            f"call_ended.reason must be in {sorted(_VALID_END_REASONS)}",
        )
    return (
        CallEndedEvent(
            schema_version=env.schema_version,
            call_id=env.call_id,
            seq=env.seq,
            ts=env.ts,
            ts_raw=env.ts_raw,
            reason=cast(CallEndReason, reason),
            body_digest=env.digest,
            synthesized_seq=env.synthesized_seq,
        ),
        None,
        "",
    )
