"""Input format autodetection for canonical, transcript, OpenAI-chat, and Ultravox.

Invariants upheld:
- Pure classification without mutating input objects.
- Ultravox detection uses case-insensitive substring matching on message roles.
"""

from __future__ import annotations

import json
from enum import StrEnum
from typing import cast


class InputFormat(StrEnum):
    """Supported input stream and transcript formats."""

    CANONICAL_JSONL = "canonical_jsonl"
    TRANSCRIPT = "transcript"
    OPENAI_CHAT = "openai_chat"
    ULTRAVOX = "ultravox"


def extract_messages(obj: dict[str, object]) -> list[dict[str, object]] | None:
    """Return message dicts from supported transcript envelope keys if present."""
    for key in ("messages", "call_messages", "results"):
        val = obj.get(key)
        if isinstance(val, list):
            return [cast(dict[str, object], m) for m in val if isinstance(m, dict)]
    return None


def _looks_ultravox(msgs: list[dict[str, object]]) -> bool:
    for msg in msgs:
        role = str(msg.get("role", "")).lower()
        if "message_role_" in role or "tool_call" in role or "tool_result" in role:
            return True
    return False


def _looks_openai(msgs: list[dict[str, object]]) -> bool:
    for msg in msgs:
        if "tool_calls" in msg or "tool_call_id" in msg:
            return True
        role = str(msg.get("role", "")).lower()
        if role in {"assistant", "system", "tool"}:
            return True
    return False


def detect_format_from_object(obj: dict[str, object]) -> InputFormat:
    """Classify a single parsed JSON object into an InputFormat."""
    if "schema_version" in obj and "type" in obj:
        return InputFormat.CANONICAL_JSONL
    msgs = extract_messages(obj)
    if msgs is not None:
        if _looks_ultravox(msgs):
            return InputFormat.ULTRAVOX
        if _looks_openai(msgs):
            return InputFormat.OPENAI_CHAT
        return InputFormat.TRANSCRIPT
    return InputFormat.CANONICAL_JSONL


def detect_format(text: str) -> InputFormat:
    """Auto-detect InputFormat from raw JSON or JSONL text."""
    stripped = text.strip()
    if not stripped:
        return InputFormat.CANONICAL_JSONL
    if stripped.startswith("{"):
        try:
            obj = json.loads(stripped)
            if isinstance(obj, dict):
                return detect_format_from_object(cast(dict[str, object], obj))
        except ValueError:
            pass
    for line in stripped.splitlines():
        candidate = line.strip()
        if not candidate:
            continue
        try:
            obj = json.loads(candidate)
            if isinstance(obj, dict):
                return detect_format_from_object(cast(dict[str, object], obj))
        except ValueError:
            return InputFormat.CANONICAL_JSONL
    return InputFormat.CANONICAL_JSONL
