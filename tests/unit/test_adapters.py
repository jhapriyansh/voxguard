"""Unit tests for input format autodetection and schema adapters."""

from __future__ import annotations

from pathlib import Path

import pytest

from voxguard.schema import (
    CallEndedEvent,
    CallStartedEvent,
    ToolCallEvent,
    ToolResultEvent,
    TurnEvent,
)
from voxguard.schema.adapters import InputFormat, adapt_file, adapt_text, detect_format

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures" / "adapters"


@pytest.mark.quick
def test_canonical_jsonl_fixture_autodetects_without_synthesized_seq() -> None:
    out = adapt_file(FIXTURES_DIR / "canonical.jsonl")
    assert out.detected_format == InputFormat.CANONICAL_JSONL
    assert not out.dead_letters
    assert len(out.events) == 3
    assert isinstance(out.events[0], CallStartedEvent)
    assert isinstance(out.events[1], TurnEvent)
    assert isinstance(out.events[2], CallEndedEvent)
    assert all(not ev.synthesized_seq for ev in out.events)


@pytest.mark.quick
def test_transcript_fixture_autodetects_and_synthesizes_seq() -> None:
    out = adapt_file(FIXTURES_DIR / "transcript.json")
    assert out.detected_format == InputFormat.TRANSCRIPT
    assert not out.dead_letters
    assert len(out.events) == 4
    assert [ev.seq for ev in out.events] == [0, 1, 2, 3]
    assert all(ev.synthesized_seq for ev in out.events)
    assert isinstance(out.events[0], CallStartedEvent)
    assert out.events[0].crm.emi_amount == 4200.0


@pytest.mark.quick
def test_openai_chat_fixture_maps_tool_calls_and_results() -> None:
    out = adapt_file(FIXTURES_DIR / "openai_chat.json")
    assert out.detected_format == InputFormat.OPENAI_CHAT
    assert not out.dead_letters
    tool_calls = [ev for ev in out.events if isinstance(ev, ToolCallEvent)]
    tool_results = [ev for ev in out.events if isinstance(ev, ToolResultEvent)]
    assert len(tool_calls) == 1
    assert tool_calls[0].tool_name == "verify_identity"
    assert tool_calls[0].args["factor"] == "dob"
    assert len(tool_results) == 1
    assert tool_results[0].call_ref == "call_abc1"
    assert tool_results[0].result["verified"] is True


@pytest.mark.quick
def test_ultravox_fixture_handles_case_insensitive_roles() -> None:
    out = adapt_file(FIXTURES_DIR / "ultravox.json")
    assert out.detected_format == InputFormat.ULTRAVOX
    assert not out.dead_letters
    assert [ev.seq for ev in out.events] == [0, 1, 2, 3, 4, 5]
    turns = [ev for ev in out.events if isinstance(ev, TurnEvent)]
    assert [t.speaker for t in turns] == ["agent", "customer"]
    assert any(
        isinstance(ev, ToolCallEvent) and ev.tool_name == "verify_identity" for ev in out.events
    )
    assert any(isinstance(ev, ToolResultEvent) and ev.ok for ev in out.events)


@pytest.mark.quick
def test_adapt_text_handles_malformed_lines_safely() -> None:
    assert detect_format("") == InputFormat.CANONICAL_JSONL
    out = adapt_text("{bad json\n", fmt=InputFormat.TRANSCRIPT)
    assert not out.events
    assert len(out.dead_letters) == 1
