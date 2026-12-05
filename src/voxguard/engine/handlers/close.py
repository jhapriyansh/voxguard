"""Handler for CallEndedEvent processing in the streaming engine."""

from voxguard.engine.call_state import CallState
from voxguard.schema.events import CallEndedEvent


def handle_call_ended(st: CallState, ev: CallEndedEvent) -> None:
    """Process a call ended event."""
    st.call_ended_seen = True
