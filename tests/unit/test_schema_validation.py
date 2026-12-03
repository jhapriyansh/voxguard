"""Unit tests for canonical event schema and strict poison-event validation."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest

from voxguard.schema import (
    CallEndedEvent,
    CallStartedEvent,
    ToolCallEvent,
    ToolResultEvent,
    TransferEvent,
    TurnEvent,
    ValidationConfig,
    ValidationErrorCode,
    parse_event_bytes,
    parse_event_dict,
)


def _valid_call_started() -> dict[str, object]:
    return {
        "schema_version": 1,
        "call_id": "call-001",
        "seq": 0,
        "ts": "2026-12-03T10:15:30.123+05:30",
        "type": "call_started",
        "customer_id": "cust-101",
        "loan_id": "loan-202",
        "campaign": "emi_reminder",
        "agent_version": "v1.4.2",
        "customer_tz": "Asia/Kolkata",
        "preferred_language": "en-IN",
        "crm": {
            "emi_amount": 5200.0,
            "due_amount": 5200.0,
            "min_payable": 1500.0,
            "late_fee": 250.0,
            "total_outstanding": 42000.0,
            "overdue_days": 5,
            "due_date": "2026-11-28",
        },
        "flags": {
            "dnc": False,
            "hardship": False,
            "dispute_open": False,
            "person_confirmed": False,
        },
    }


@pytest.mark.quick
def test_valid_canonical_events_parse_and_freeze() -> None:
    r0 = parse_event_dict(_valid_call_started())
    assert r0.ok and isinstance(r0.event, CallStartedEvent)
    assert r0.event.crm.allowed_amounts() == frozenset({5200.0, 1500.0, 250.0, 42000.0})

    r1 = parse_event_dict(
        {
            "schema_version": 1,
            "call_id": "call-001",
            "seq": 1,
            "ts": "2026-12-03T10:15:35.500+05:30",
            "type": "turn",
            "speaker": "agent",
            "text": "Hello, I am an AI assistant calling regarding your EMI.",
            "lang": "en-IN",
            "asr_confidence": 0.96,
        }
    )
    assert r1.ok and isinstance(r1.event, TurnEvent)
    assert r1.event.text_truncated is False

    r2 = parse_event_dict(
        {
            "schema_version": 1,
            "call_id": "call-001",
            "seq": 2,
            "ts": "2026-12-03T10:15:40.000Z",
            "type": "tool_call",
            "tool_name": "verify_identity",
            "call_ref": "ref-1",
            "args": {"factor": "dob", "value": "1999-01-01"},
        }
    )
    assert r2.ok and isinstance(r2.event, ToolCallEvent)
    with pytest.raises(TypeError):
        r2.event.args["factor"] = "pin"  # type: ignore[index]

    r3 = parse_event_dict(
        {
            "schema_version": 1,
            "call_id": "call-001",
            "seq": 3,
            "ts": "2026-12-03T10:15:41.000Z",
            "type": "tool_result",
            "call_ref": "ref-1",
            "ok": True,
            "result": {"verified": True, "attempts": 1},
        }
    )
    assert r3.ok and isinstance(r3.event, ToolResultEvent)

    r4 = parse_event_dict(
        {
            "schema_version": 1,
            "call_id": "call-001",
            "seq": 4,
            "ts": "2026-12-03T10:15:45.000Z",
            "type": "transfer",
            "target": "human",
            "reason": "customer_requested",
        }
    )
    assert r4.ok and isinstance(r4.event, TransferEvent)

    r5 = parse_event_dict(
        {
            "schema_version": 1,
            "call_id": "call-001",
            "seq": 5,
            "ts": "2026-12-03T10:15:50.000Z",
            "type": "call_ended",
            "reason": "transfer",
        }
    )
    assert r5.ok and isinstance(r5.event, CallEndedEvent)


@pytest.mark.quick
@pytest.mark.parametrize(
    ("raw_bytes", "expected_code"),
    [
        (b'{"broken": ', ValidationErrorCode.MALFORMED_JSON),
        (b"\xff\xfe\xfd", ValidationErrorCode.INVALID_UTF8),
        (b"[1, 2, 3]", ValidationErrorCode.NOT_OBJECT),
        (
            b'{"schema_version": 1, "call_id": "c1", "seq": 0, '
            b'"ts": "2026-12-03T10:00:00Z", "type": "bogus"}',
            ValidationErrorCode.UNKNOWN_TYPE,
        ),
        (
            b'{"schema_version": 2, "call_id": "c1", "seq": 0, '
            b'"ts": "2026-12-03T10:00:00Z", "type": "call_ended", "reason": "completed"}',
            ValidationErrorCode.UNKNOWN_SCHEMA_VERSION,
        ),
        (
            b'{"schema_version": true, "call_id": "c1", "seq": 0, '
            b'"ts": "2026-12-03T10:00:00Z", "type": "call_ended", "reason": "completed"}',
            ValidationErrorCode.UNKNOWN_SCHEMA_VERSION,
        ),
        (
            b'{"schema_version": 1, "call_id": "c1", "seq": -1, '
            b'"ts": "2026-12-03T10:00:00Z", "type": "call_ended", "reason": "completed"}',
            ValidationErrorCode.INVALID_SEQ,
        ),
        (
            b'{"schema_version": 1, "call_id": "c1", "seq": 1.5, '
            b'"ts": "2026-12-03T10:00:00Z", "type": "call_ended", "reason": "completed"}',
            ValidationErrorCode.INVALID_SEQ,
        ),
        (
            b'{"schema_version": 1, "call_id": "c1", "seq": true, '
            b'"ts": "2026-12-03T10:00:00Z", "type": "call_ended", "reason": "completed"}',
            ValidationErrorCode.INVALID_SEQ,
        ),
        (
            b'{"schema_version": 1, "call_id": "c1", "seq": 0, '
            b'"ts": "2026-12-03T10:00:00", "type": "call_ended", "reason": "completed"}',
            ValidationErrorCode.INVALID_TIMESTAMP,
        ),
        (
            b'{"schema_version": 1, "call_id": "c1", "seq": 0, '
            b'"ts": "2026-12-03T10:00:00Z", "type": "turn", '
            b'"speaker": "agent", "text": "hi", "asr_confidence": NaN}',
            ValidationErrorCode.MALFORMED_JSON,
        ),
    ],
)
def test_poison_bytes_quarantined_to_dead_letter(
    raw_bytes: bytes,
    expected_code: ValidationErrorCode,
) -> None:
    res = parse_event_bytes(raw_bytes)
    assert not res.ok
    assert res.event is None
    assert res.dead_letter is not None
    # orjson raises JSONDecodeError on NaN; stdlib fallback raises ValueError("Non-finite...").
    if b"NaN" in raw_bytes:
        assert res.dead_letter.error_code in {
            ValidationErrorCode.MALFORMED_JSON.value,
            ValidationErrorCode.NON_FINITE_NUMBER.value,
        }
    else:
        assert res.dead_letter.error_code == expected_code.value


@pytest.mark.quick
def test_nan_and_infinity_rejected_in_dict() -> None:
    res = parse_event_dict(
        {
            "schema_version": 1,
            "call_id": "c-nan",
            "seq": 0,
            "ts": "2026-12-03T10:00:00Z",
            "type": "turn",
            "speaker": "agent",
            "text": "ok",
            "asr_confidence": float("nan"),
        }
    )
    assert res.dead_letter is not None
    assert res.dead_letter.error_code == ValidationErrorCode.NON_FINITE_NUMBER.value
    assert res.dead_letter.call_id == "c-nan"


@pytest.mark.quick
def test_timestamp_skew_rejected_when_enforced() -> None:
    cfg = ValidationConfig(
        enforce_clock_skew=True,
        reference_now=datetime(2026, 12, 3, 12, 0, 0, tzinfo=UTC),
        max_future_skew_seconds=60,
        max_past_skew_seconds=3600,
    )
    future = parse_event_dict(
        {
            "schema_version": 1,
            "call_id": "c-skew",
            "seq": 0,
            "ts": "2026-12-03T13:00:00Z",
            "type": "call_ended",
            "reason": "completed",
        },
        config=cfg,
    )
    assert future.dead_letter is not None
    assert future.dead_letter.error_code == ValidationErrorCode.TIMESTAMP_SKEW.value


@pytest.mark.quick
def test_oversized_turn_text_truncated_and_flagged() -> None:
    long_text = "a" * 25_000
    res = parse_event_dict(
        {
            "schema_version": 1,
            "call_id": "c-long",
            "seq": 0,
            "ts": "2026-12-03T10:00:00Z",
            "type": "turn",
            "speaker": "agent",
            "text": long_text,
        }
    )
    assert res.ok and isinstance(res.event, TurnEvent)
    assert len(res.event.text) == 20_000
    assert res.event.text_truncated is True


@pytest.mark.quick
def test_args_excessive_depth_and_size_rejected() -> None:
    deep: dict[str, object] = {"leaf": 1}
    for _ in range(10):
        deep = {"nested": deep}
    res_depth = parse_event_dict(
        {
            "schema_version": 1,
            "call_id": "c-deep",
            "seq": 1,
            "ts": "2026-12-03T10:00:00Z",
            "type": "tool_call",
            "tool_name": "fetch_account",
            "call_ref": "r1",
            "args": deep,
        }
    )
    assert res_depth.dead_letter is not None
    assert res_depth.dead_letter.error_code == ValidationErrorCode.EXCESSIVE_DEPTH.value

    big_args = {"blob": "x" * 70_000}
    res_size = parse_event_dict(
        {
            "schema_version": 1,
            "call_id": "c-big",
            "seq": 1,
            "ts": "2026-12-03T10:00:00Z",
            "type": "tool_call",
            "tool_name": "fetch_account",
            "call_ref": "r1",
            "args": big_args,
        }
    )
    assert res_size.dead_letter is not None
    assert res_size.dead_letter.error_code == ValidationErrorCode.OVERSIZED_PAYLOAD.value


@pytest.mark.quick
def test_dead_letter_preview_truncated_and_scrubs_pii() -> None:
    poison = json.dumps(
        {
            "schema_version": 99,
            "call_id": "c-pii",
            "pan": "ABCDE1234F",
            "card": "4111111111111111",
            "pad": "z" * 4000,
        }
    ).encode("utf-8")
    res = parse_event_bytes(poison)
    assert res.dead_letter is not None
    assert len(res.dead_letter.raw_preview.encode("utf-8")) <= 2048
    assert "ABCDE1234F" not in res.dead_letter.raw_preview
    assert "4111111111111111" not in res.dead_letter.raw_preview
    assert res.dead_letter.call_id == "c-pii"
