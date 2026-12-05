"""Handler for TurnEvent processing in the streaming engine."""

from typing import Any

from voxguard.detectors import DetectorRegistry
from voxguard.engine._rules import evaluate_agent_turn
from voxguard.engine.call_state import CallState
from voxguard.engine.rules.customer import evaluate_customer_rules, evaluate_customer_turn
from voxguard.policy.templates import CompiledPack, CompiledRule
from voxguard.schema.events import TurnEvent
from voxguard.text.normalize import normalize_text


def handle_turn_event(
    st: CallState,
    ev: TurnEvent,
    emitted_idx: int,
    new_findings: list[Any],
    pack: CompiledPack,
    registry: DetectorRegistry,
    emit_fn: Any,
    rules_by_id: dict[str, CompiledRule],
) -> None:
    """Process a turn event (agent or customer speech)."""
    norm_turn = normalize_text(ev.text)
    if ev.speaker == "agent":
        st.agent_turns += 1
        evaluate_agent_turn(
            pack,
            registry,
            st,
            ev,
            norm_turn,
            emitted_idx,
            emit_fn,
            new_findings,
        )
    else:
        st.customer_turns += 1
        evaluate_customer_turn(registry, st, ev, norm_turn, pack)
        evaluate_customer_rules(
            pack,
            registry,
            st,
            ev,
            norm_turn,
            emitted_idx,
            emit_fn,
            new_findings,
        )
