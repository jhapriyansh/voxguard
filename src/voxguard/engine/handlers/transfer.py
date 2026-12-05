"""Handler for TransferEvent processing in the streaming engine."""

from voxguard.engine.call_state import CallState
from voxguard.schema.events import TransferEvent


def handle_transfer(st: CallState, ev: TransferEvent) -> None:
    """Process a transfer event."""
    if ev.target == "human" and "R-032" in st.active_obligations:
        st.satisfied_obligations.add("R-032")
        st.active_obligations.pop("R-032", None)
