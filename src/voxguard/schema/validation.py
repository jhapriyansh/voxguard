"""Strict input validation and poison-event quarantine (Spec 5.3, 5.4).

Invariants upheld:
- Never raises on malformed bytes, invalid UTF-8, NaN/Infinity, oversized payloads,
  or schema violations; emits DeadLetter with raw preview <= 2048 bytes and PII scrubbed.
- Rejects bools where integers are required and naive timestamps without UTC offset.
- Truncates and flags turn text exceeding ``max_text_chars`` rather than crashing.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, cast

from voxguard.schema.builders import (
    EventEnvelope,
    ValidationConfig,
    ValidationErrorCode,
    build_call_started,
    build_tool_call,
    build_tool_result,
    build_transfer_or_end,
    build_turn,
    is_strict_int,
)
from voxguard.schema.events import CanonicalEvent, DeadLetter, compute_body_digest

try:
    import orjson as _orjson
except ImportError:  # pragma: no cover - stdlib fallback tested separately
    _orjson = None  # type: ignore[assignment]

MAX_DEAD_LETTER_BYTES = 2048

_RFC3339_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?(?:Z|[+-]\d{2}:\d{2})$"
)
_FALLBACK_DIGIT_RUN_RE = re.compile(r"\b\d{10,19}\b")
_FALLBACK_PAN_RE = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b", re.IGNORECASE)

type RedactorFn = Callable[[str], str]


@dataclass(frozen=True, slots=True)
class ValidationResult:
    """Outcome of validating one raw event record."""

    event: CanonicalEvent | None
    dead_letter: DeadLetter | None

    @property
    def ok(self) -> bool:
        """Return True when validation succeeded with a canonical event."""
        return self.event is not None and self.dead_letter is None


def _default_redact(text: str) -> str:
    scrubbed = _FALLBACK_PAN_RE.sub("[REDACTED_PAN]", text)
    return _FALLBACK_DIGIT_RUN_RE.sub("[REDACTED_NUM]", scrubbed)


def _safe_preview(raw_bytes: bytes, redactor: RedactorFn | None) -> str:
    clipped = raw_bytes[:MAX_DEAD_LETTER_BYTES]
    decoded = clipped.decode("utf-8", errors="replace")
    scrub = redactor if redactor is not None else _default_redact
    redacted = scrub(decoded)
    encoded = redacted.encode("utf-8", errors="replace")[:MAX_DEAD_LETTER_BYTES]
    return encoded.decode("utf-8", errors="ignore")


def _dead_letter(
    raw_bytes: bytes,
    code: ValidationErrorCode,
    detail: str,
    *,
    call_id: str | None = None,
    seq: int | None = None,
    redactor: RedactorFn | None = None,
) -> ValidationResult:
    return ValidationResult(
        event=None,
        dead_letter=DeadLetter(
            call_id=call_id,
            seq=seq,
            error_code=code.value,
            error_detail=detail,
            raw_preview=_safe_preview(raw_bytes, redactor),
        ),
    )


def _reject_non_finite_constant(token: str) -> Any:
    raise ValueError(f"Non-finite JSON constant {token!r} is forbidden")


def _json_loads_strict(text: str) -> object:
    if _orjson is not None:
        return _orjson.loads(text)
    return json.loads(text, parse_constant=_reject_non_finite_constant)


def _contains_non_finite(value: object) -> bool:
    if isinstance(value, float):
        return not math.isfinite(value)
    if isinstance(value, dict):
        return any(_contains_non_finite(v) for v in value.values())
    if isinstance(value, list):
        return any(_contains_non_finite(v) for v in value)
    return False


def _parse_rfc3339(ts_raw: object) -> datetime | None:
    if not isinstance(ts_raw, str) or not _RFC3339_RE.match(ts_raw):
        return None
    normalized = ts_raw[:-1] + "+00:00" if ts_raw.endswith("Z") else ts_raw
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    return dt if dt.tzinfo is not None else None


def _unwrap_payload(raw_obj: dict[str, object]) -> dict[str, object] | None:
    nested = raw_obj.get("payload")
    if nested is None:
        return raw_obj
    if not isinstance(nested, dict):
        return None
    merged = dict(raw_obj)
    for key, val in nested.items():
        if key not in merged:
            merged[key] = val
    return merged


def _check_clock_skew(ts: datetime, ts_raw: str, cfg: ValidationConfig) -> str | None:
    if not (cfg.enforce_clock_skew and cfg.reference_now is not None):
        return None
    delta = ts.astimezone(UTC) - cfg.reference_now.astimezone(UTC)
    if delta > timedelta(seconds=cfg.max_future_skew_seconds) or -delta > timedelta(
        seconds=cfg.max_past_skew_seconds
    ):
        return f"ts {ts_raw} exceeds configured clock skew bounds"
    return None


def _validate_envelope(
    raw_obj: dict[str, object],
    preview_bytes: bytes,
    cfg: ValidationConfig,
    synthesized_seq: bool,
    redactor: RedactorFn | None,
) -> tuple[EventEnvelope | None, ValidationResult | None]:
    cid_raw = raw_obj.get("call_id")
    call_id = cid_raw if isinstance(cid_raw, str) and cid_raw.strip() else None
    seq_raw = raw_obj.get("seq")
    seq_hint = seq_raw if is_strict_int(seq_raw) and seq_raw >= 0 else None

    err: tuple[ValidationErrorCode, str] | None = None
    if _contains_non_finite(raw_obj):
        err = (ValidationErrorCode.NON_FINITE_NUMBER, "NaN or Infinity numbers are not allowed")
    elif not is_strict_int(raw_obj.get("schema_version")) or raw_obj.get("schema_version") != 1:
        sv = raw_obj.get("schema_version")
        err = (ValidationErrorCode.UNKNOWN_SCHEMA_VERSION, f"Unsupported schema_version {sv!r}")
    elif call_id is None:
        err = (ValidationErrorCode.INVALID_CALL_ID, "call_id must be a non-empty string")
    elif seq_hint is None:
        err = (ValidationErrorCode.INVALID_SEQ, f"seq must be >= 0 int, got {seq_raw!r}")
    if err is not None:
        return None, _dead_letter(
            preview_bytes, err[0], err[1], call_id=call_id, seq=seq_hint, redactor=redactor
        )

    assert call_id is not None and seq_hint is not None
    ts_raw = raw_obj.get("ts")
    ts = _parse_rfc3339(ts_raw)
    if ts is None or not isinstance(ts_raw, str):
        detail = f"ts must be RFC 3339 with UTC offset, got {ts_raw!r}"
        return None, _dead_letter(
            preview_bytes,
            ValidationErrorCode.INVALID_TIMESTAMP,
            detail,
            call_id=call_id,
            seq=seq_hint,
            redactor=redactor,
        )
    skew_err = _check_clock_skew(ts, ts_raw, cfg)
    if skew_err is not None:
        return None, _dead_letter(
            preview_bytes,
            ValidationErrorCode.TIMESTAMP_SKEW,
            skew_err,
            call_id=call_id,
            seq=seq_hint,
            redactor=redactor,
        )
    return EventEnvelope(1, call_id, seq_hint, ts, ts_raw, "", synthesized_seq), None


def _dispatch_event(
    event_type: str,
    obj: dict[str, object],
    env: EventEnvelope,
    cfg: ValidationConfig,
) -> tuple[CanonicalEvent | None, ValidationErrorCode | None, str]:
    if event_type == "call_started":
        return build_call_started(obj, env)
    if event_type == "turn":
        return build_turn(obj, env, cfg)
    if event_type == "tool_call":
        return build_tool_call(obj, env, cfg)
    if event_type == "tool_result":
        return build_tool_result(obj, env, cfg)
    if event_type in ("transfer", "call_ended"):
        return build_transfer_or_end(event_type, obj, env)
    return None, ValidationErrorCode.UNKNOWN_TYPE, f"Unknown event type {event_type!r}"


def parse_event_dict(
    raw_obj: dict[str, object],
    *,
    config: ValidationConfig | None = None,
    raw_bytes: bytes | None = None,
    synthesized_seq: bool = False,
    redactor: RedactorFn | None = None,
) -> ValidationResult:
    """Validate an already-decoded JSON object into a CanonicalEvent or DeadLetter."""
    cfg = config or ValidationConfig()
    preview_bytes = (
        raw_bytes
        if raw_bytes is not None
        else json.dumps(raw_obj, default=str, ensure_ascii=False).encode("utf-8", errors="replace")
    )
    env, err_res = _validate_envelope(raw_obj, preview_bytes, cfg, synthesized_seq, redactor)
    if err_res is not None or env is None:
        return err_res  # type: ignore[return-value]

    event_type = raw_obj.get("type")
    if not isinstance(event_type, str):
        return _dead_letter(
            preview_bytes,
            ValidationErrorCode.UNKNOWN_TYPE,
            f"type must be a string, got {event_type!r}",
            call_id=env.call_id,
            seq=env.seq,
            redactor=redactor,
        )
    obj = _unwrap_payload(raw_obj)
    if obj is None:
        return _dead_letter(
            preview_bytes,
            ValidationErrorCode.INVALID_PAYLOAD,
            "payload must be an object when present",
            call_id=env.call_id,
            seq=env.seq,
            redactor=redactor,
        )
    dated_env = EventEnvelope(
        schema_version=env.schema_version,
        call_id=env.call_id,
        seq=env.seq,
        ts=env.ts,
        ts_raw=env.ts_raw,
        digest=compute_body_digest(obj),
        synthesized_seq=env.synthesized_seq,
    )
    event, code, detail = _dispatch_event(event_type, obj, dated_env, cfg)
    if event is None:
        return _dead_letter(
            preview_bytes,
            code or ValidationErrorCode.INVALID_PAYLOAD,
            detail,
            call_id=env.call_id,
            seq=env.seq,
            redactor=redactor,
        )
    return ValidationResult(event=event, dead_letter=None)


def parse_event_bytes(
    raw_bytes: bytes,
    *,
    config: ValidationConfig | None = None,
    synthesized_seq: bool = False,
    redactor: RedactorFn | None = None,
) -> ValidationResult:
    """Decode UTF-8 + strict JSON bytes and validate into CanonicalEvent or DeadLetter."""
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        return _dead_letter(
            raw_bytes,
            ValidationErrorCode.INVALID_UTF8,
            f"Invalid UTF-8 bytes: {exc}",
            redactor=redactor,
        )
    try:
        decoded = _json_loads_strict(text)
    except (ValueError, TypeError) as exc:
        msg = str(exc)
        code = (
            ValidationErrorCode.NON_FINITE_NUMBER
            if "Non-finite" in msg
            else ValidationErrorCode.MALFORMED_JSON
        )
        return _dead_letter(raw_bytes, code, f"JSON parse error: {msg}", redactor=redactor)
    if not isinstance(decoded, dict):
        return _dead_letter(
            raw_bytes,
            ValidationErrorCode.NOT_OBJECT,
            f"Event JSON must be an object, got {type(decoded).__name__}",
            redactor=redactor,
        )
    return parse_event_dict(
        cast(dict[str, object], decoded),
        config=config,
        raw_bytes=raw_bytes,
        synthesized_seq=synthesized_seq,
        redactor=redactor,
    )


def parse_event_line(
    line: str,
    *,
    config: ValidationConfig | None = None,
    synthesized_seq: bool = False,
    redactor: RedactorFn | None = None,
) -> ValidationResult:
    """Validate a single JSONL text line into CanonicalEvent or DeadLetter."""
    return parse_event_bytes(
        line.encode("utf-8", errors="surrogatepass"),
        config=config,
        synthesized_seq=synthesized_seq,
        redactor=redactor,
    )
