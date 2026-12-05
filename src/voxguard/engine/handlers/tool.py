"""Handler for ToolCallEvent and ToolResultEvent processing in the streaming engine."""

from typing import Any

from voxguard.engine._rules import apply_tool_result, evaluate_tool_call
from voxguard.engine.call_state import CallState
from voxguard.policy.templates import CompiledPack
from voxguard.schema.events import ToolCallEvent, ToolResultEvent


def handle_tool_call(
    st: CallState,
    ev: ToolCallEvent,
    emitted_idx: int,
    new_findings: list[Any],
    pack: CompiledPack,
    emit_fn: Any,
) -> None:
    """Process a tool call event."""
    st.pending_tool_calls[ev.call_ref] = (ev.tool_name, ev.seq)
    st.tools_called.add(ev.tool_name)
    evaluate_tool_call(pack, st, ev, emitted_idx, emit_fn, new_findings)


def handle_tool_result(st: CallState, ev: ToolResultEvent) -> None:
    """Process a tool result event."""
    apply_tool_result(st, ev)
