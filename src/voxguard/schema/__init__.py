"""Canonical event schema, context models, and strict validation for VoxGuard.

Invariants upheld:
- All event and context objects are immutable (frozen dataclasses with slots).
- Poison events never raise unhandled exceptions past the validator boundary; they emit
  structured DeadLetter records with bounded, sanitized previews.
"""

from voxguard.schema.builders import ValidationConfig, ValidationErrorCode
from voxguard.schema.context import CallContext, CallFlags, CrmSnapshot
from voxguard.schema.events import (
    CallEndedEvent,
    CallStartedEvent,
    CanonicalEvent,
    DeadLetter,
    EventType,
    ToolCallEvent,
    ToolResultEvent,
    TransferEvent,
    TurnEvent,
)
from voxguard.schema.validation import (
    ValidationResult,
    parse_event_bytes,
    parse_event_dict,
    parse_event_line,
)

__all__ = [
    "CallContext",
    "CallEndedEvent",
    "CallFlags",
    "CallStartedEvent",
    "CanonicalEvent",
    "CrmSnapshot",
    "DeadLetter",
    "EventType",
    "ToolCallEvent",
    "ToolResultEvent",
    "TransferEvent",
    "TurnEvent",
    "ValidationConfig",
    "ValidationErrorCode",
    "ValidationResult",
    "parse_event_bytes",
    "parse_event_dict",
    "parse_event_line",
]
