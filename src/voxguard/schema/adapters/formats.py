"""Format autodetection and converters for canonical, transcript, OpenAI, and Ultravox.

Invariants upheld:
- Adapted formats mark all emitted events with ``synthesized_seq=True``.
- Every converted event passes through strict schema validation.
- Unknown or malformed inputs yield DeadLetter records instead of raising.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import cast

from voxguard.schema.adapters.common import (
    build_call_ended_dict,
    build_call_started_dict,
    coerce_object,
    coerce_ts,
    parse_base_ts,
)
from voxguard.schema.adapters.detect import (
    InputFormat,
    detect_format,
    extract_messages,
)
from voxguard.schema.builders import ValidationConfig, ValidationErrorCode
from voxguard.schema.events import CanonicalEvent, DeadLetter
from voxguard.schema.validation import parse_event_bytes, parse_event_dict


@dataclass(frozen=True, slots=True)
class AdaptOutput:
    """Result of adapting an input file or text stream."""

    detected_format: InputFormat
    events: tuple[CanonicalEvent, ...]
    dead_letters: tuple[DeadLetter, ...]


def _validate_dicts(
    raw_dicts: list[dict[str, object]],
    *,
    synthesized_seq: bool,
    config: ValidationConfig | None,
) -> tuple[list[CanonicalEvent], list[DeadLetter]]:
    events: list[CanonicalEvent] = []
    dead_letters: list[DeadLetter] = []
    for item in raw_dicts:
        res = parse_event_dict(item, config=config, synthesized_seq=synthesized_seq)
        if res.event is not None:
            events.append(res.event)
        elif res.dead_letter is not None:
            dead_letters.append(res.dead_letter)
    return events, dead_letters


def _adapt_transcript_object(obj: dict[str, object]) -> list[dict[str, object]]:
    call_id = str(obj.get("call_id") or obj.get("id") or "adapted-call")
    meta = (
        cast(dict[str, object], obj.get("metadata"))
        if isinstance(obj.get("metadata"), dict)
        else {}
    )
    base_ts = parse_base_ts(meta)
    msgs = extract_messages(obj) or []
    out: list[dict[str, object]] = [
        build_call_started_dict(call_id, meta, coerce_ts(None, 0, base_ts))
    ]
    seq = 1
    for msg in msgs:
        raw_speaker = str(msg.get("speaker") or msg.get("role") or "customer").lower()
        speaker = "agent" if raw_speaker in {"agent", "assistant", "bot"} else "customer"
        text = str(msg.get("text") if msg.get("text") is not None else msg.get("content", ""))
        ts_raw = coerce_ts(msg.get("timestamp") or msg.get("ts"), seq, base_ts)
        turn_obj: dict[str, object] = {
            "schema_version": 1,
            "call_id": call_id,
            "seq": seq,
            "ts": ts_raw,
            "type": "turn",
            "speaker": speaker,
            "text": text,
        }
        if msg.get("lang") is not None:
            turn_obj["lang"] = msg["lang"]
        if msg.get("asr_confidence") is not None:
            turn_obj["asr_confidence"] = msg["asr_confidence"]
        out.append(turn_obj)
        seq += 1
    out.append(build_call_ended_dict(call_id, seq, coerce_ts(None, seq, base_ts)))
    return out


def _openai_tool_calls_to_dicts(
    call_id: str, tool_calls: object, raw_ts: object, base_ts: datetime, seq_start: int
) -> tuple[list[dict[str, object]], int]:
    if not isinstance(tool_calls, list):
        return [], seq_start
    events: list[dict[str, object]] = []
    seq = seq_start
    for idx, tc in enumerate(tool_calls):
        if not isinstance(tc, dict):
            continue
        fn_raw = tc.get("function")
        fn = cast(dict[str, object], fn_raw) if isinstance(fn_raw, dict) else {}
        args = coerce_object(fn.get("arguments") if "arguments" in fn else tc.get("args"))
        events.append(
            {
                "schema_version": 1,
                "call_id": call_id,
                "seq": seq,
                "ts": coerce_ts(raw_ts, seq, base_ts),
                "type": "tool_call",
                "tool_name": str(fn.get("name") or tc.get("name") or "unknown_tool"),
                "call_ref": str(tc.get("id") or f"ref-{seq}-{idx}"),
                "args": args,
            }
        )
        seq += 1
    return events, seq


def _adapt_openai_object(obj: dict[str, object]) -> list[dict[str, object]]:
    call_id = str(obj.get("call_id") or obj.get("id") or "openai-call")
    raw_meta = obj.get("metadata")
    meta = cast(dict[str, object], raw_meta) if isinstance(raw_meta, dict) else {}
    base_ts = parse_base_ts(meta)
    out: list[dict[str, object]] = [
        build_call_started_dict(call_id, meta, coerce_ts(None, 0, base_ts))
    ]
    seq = 1
    for msg in extract_messages(obj) or []:
        role = str(msg.get("role", "")).lower()
        if role == "system":
            continue
        raw_ts = msg.get("timestamp") or msg.get("ts")
        if role == "tool":
            out.append(
                {
                    "schema_version": 1,
                    "call_id": call_id,
                    "seq": seq,
                    "ts": coerce_ts(raw_ts, seq, base_ts),
                    "type": "tool_result",
                    "call_ref": str(msg.get("tool_call_id") or f"ref-{seq}"),
                    "ok": bool(msg.get("ok", True)),
                    "result": coerce_object(msg.get("content")),
                }
            )
            seq += 1
            continue
        content = msg.get("content") or msg.get("text")
        if isinstance(content, str) and content:
            speaker = "agent" if role in {"assistant", "agent"} else "customer"
            out.append(
                {
                    "schema_version": 1,
                    "call_id": call_id,
                    "seq": seq,
                    "ts": coerce_ts(raw_ts, seq, base_ts),
                    "type": "turn",
                    "speaker": speaker,
                    "text": content,
                }
            )
            seq += 1
        tc_events, seq = _openai_tool_calls_to_dicts(
            call_id, msg.get("tool_calls"), raw_ts, base_ts, seq
        )
        out.extend(tc_events)
    out.append(build_call_ended_dict(call_id, seq, coerce_ts(None, seq, base_ts)))
    return out


def _ultravox_msg_to_dict(
    call_id: str, msg: dict[str, object], seq: int, base_ts: datetime
) -> dict[str, object]:
    role = str(msg.get("role", "")).lower()
    ts_raw = coerce_ts(msg.get("timestamp") or msg.get("ts"), seq, base_ts)
    if "tool_call" in role:
        return {
            "schema_version": 1,
            "call_id": call_id,
            "seq": seq,
            "ts": ts_raw,
            "type": "tool_call",
            "tool_name": str(msg.get("toolName") or msg.get("tool_name") or "unknown_tool"),
            "call_ref": str(msg.get("invocationId") or msg.get("call_ref") or f"uv-{seq}"),
            "args": coerce_object(msg.get("args") or msg.get("text") or msg.get("content")),
        }
    if "tool_result" in role:
        return {
            "schema_version": 1,
            "call_id": call_id,
            "seq": seq,
            "ts": ts_raw,
            "type": "tool_result",
            "call_ref": str(msg.get("invocationId") or msg.get("call_ref") or f"uv-{seq}"),
            "ok": not bool(msg.get("errorMessage")) and bool(msg.get("ok", True)),
            "result": coerce_object(msg.get("result") or msg.get("text") or msg.get("content")),
        }
    speaker = "agent" if ("agent" in role or "assistant" in role) else "customer"
    text = str(msg.get("text") if msg.get("text") is not None else msg.get("content", ""))
    return {
        "schema_version": 1,
        "call_id": call_id,
        "seq": seq,
        "ts": ts_raw,
        "type": "turn",
        "speaker": speaker,
        "text": text,
    }


def _adapt_ultravox_object(obj: dict[str, object]) -> list[dict[str, object]]:
    call_id = str(obj.get("call_id") or obj.get("callId") or obj.get("id") or "ultravox-call")
    raw_meta = obj.get("metadata")
    meta = cast(dict[str, object], raw_meta) if isinstance(raw_meta, dict) else {}
    base_ts = parse_base_ts(meta)
    out: list[dict[str, object]] = [
        build_call_started_dict(call_id, meta, coerce_ts(None, 0, base_ts))
    ]
    seq = 1
    for msg in extract_messages(obj) or []:
        out.append(_ultravox_msg_to_dict(call_id, msg, seq, base_ts))
        seq += 1
    out.append(build_call_ended_dict(call_id, seq, coerce_ts(None, seq, base_ts)))
    return out


def _adapt_single_object(obj: dict[str, object], fmt: InputFormat) -> list[dict[str, object]]:
    if fmt == InputFormat.TRANSCRIPT:
        return _adapt_transcript_object(obj)
    if fmt == InputFormat.OPENAI_CHAT:
        return _adapt_openai_object(obj)
    if fmt == InputFormat.ULTRAVOX:
        return _adapt_ultravox_object(obj)
    return [obj]


def adapt_text(
    text: str,
    *,
    fmt: InputFormat | None = None,
    config: ValidationConfig | None = None,
) -> AdaptOutput:
    """Auto-detect (unless overridden) and adapt JSON/JSONL text into canonical events."""
    detected = fmt if fmt is not None else detect_format(text)
    if detected == InputFormat.CANONICAL_JSONL:
        events: list[CanonicalEvent] = []
        dead_letters: list[DeadLetter] = []
        for line in text.splitlines():
            if not line.strip():
                continue
            res = parse_event_bytes(line.encode("utf-8", errors="surrogatepass"), config=config)
            if res.event is not None:
                events.append(res.event)
            elif res.dead_letter is not None:
                dead_letters.append(res.dead_letter)
        return AdaptOutput(detected, tuple(events), tuple(dead_letters))

    stripped = text.strip()
    raw_objs: list[dict[str, object]] = []
    dead: list[DeadLetter] = []
    if stripped.startswith("{"):
        try:
            parsed = json.loads(stripped)
            if isinstance(parsed, dict):
                raw_objs.append(cast(dict[str, object], parsed))
        except ValueError:
            pass
    if not raw_objs:
        for line in stripped.splitlines():
            cand = line.strip()
            if not cand:
                continue
            try:
                parsed = json.loads(cand)
            except ValueError as exc:
                dead.append(
                    DeadLetter(
                        call_id=None,
                        error_code=ValidationErrorCode.MALFORMED_JSON.value,
                        error_detail=str(exc),
                        raw_preview=cand[:2048],
                    )
                )
                continue
            if isinstance(parsed, dict):
                raw_objs.append(cast(dict[str, object], parsed))

    expanded: list[dict[str, object]] = []
    for obj in raw_objs:
        expanded.extend(_adapt_single_object(obj, detected))
    evts, val_dead = _validate_dicts(expanded, synthesized_seq=True, config=config)
    return AdaptOutput(detected, tuple(evts), tuple(dead + val_dead))


def adapt_file(
    path: Path,
    *,
    fmt: InputFormat | None = None,
    config: ValidationConfig | None = None,
) -> AdaptOutput:
    """Read a file (JSON or JSONL) and adapt it into canonical events."""
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        return AdaptOutput(
            InputFormat.CANONICAL_JSONL,
            (),
            (
                DeadLetter(
                    call_id=None,
                    error_code=ValidationErrorCode.INVALID_UTF8.value,
                    error_detail=str(exc),
                    raw_preview=raw[:2048].decode("utf-8", errors="replace"),
                ),
            ),
        )
    return adapt_text(text, fmt=fmt, config=config)
