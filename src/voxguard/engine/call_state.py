"""Per-call streaming state machine with __slots__ for bounded memory.

Invariants upheld:
- INV-09: Bounded memory via __slots__ and state eviction upon closure or TTL.
- Exposes read-only CallStateView and safe expression env for policy evaluation.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from voxguard.engine.reorder import ReorderBuffer, ReorderConfig
from voxguard.engine.verdict import Finding, VerdictStatus
from voxguard.schema.context import CallContext


class CallState:
    """Mutable per-call state machine maintained by the streaming engine."""

    __slots__ = (
        "active_obligations",
        "agent_turns",
        "allowed_amount_set",
        "approved_concession_values",
        "call_ended_seen",
        "call_id",
        "call_started_seen",
        "concession_approved",
        "context",
        "customer_turns",
        "degraded",
        "emitted_keys",
        "event_count",
        "findings",
        "first_ts",
        "integrity_issues",
        "last_activity_mono",
        "last_ts",
        "optout_active",
        "optout_persuasion_violated",
        "optout_resolved",
        "pending_tool_calls",
        "person_confirmed_flag",
        "_recent_agent_turns",
        "reorder",
        "rule_verdicts",
        "satisfied_obligations",
        "synthesized_seq",
        "tools_called",
        "tools_succeeded",
        "verified_flag",
        "within_calling_hours",
        "wrong_person_reported",
    )

    def __init__(
        self,
        call_id: str,
        now_mono: float,
        reorder_cfg: ReorderConfig | None = None,
    ) -> None:
        self.call_id = call_id
        self.reorder = ReorderBuffer(reorder_cfg)
        self.context: CallContext | None = None
        self.verified_flag = False
        self.person_confirmed_flag = False
        self.wrong_person_reported = False
        self.within_calling_hours: bool | None = None
        self.concession_approved = False
        self.approved_concession_values: set[float] = set()
        self.allowed_amount_set: set[float] = set()
        self.agent_turns = 0
        self.customer_turns = 0
        self.event_count = 0
        self.first_ts: datetime | None = None
        self.last_ts: datetime | None = None
        self.last_activity_mono = now_mono
        self.call_started_seen = False
        self.call_ended_seen = False
        self.degraded = False
        self.synthesized_seq = False
        self.integrity_issues: list[tuple[int, str, str]] = []
        self.pending_tool_calls: dict[str, tuple[str, int]] = {}
        self.tools_called: set[str] = set()
        self.tools_succeeded: set[str] = set()
        self.satisfied_obligations: set[str] = set()
        # rule_id -> (trigger_seq, agent_turns_at_trigger, max_agent_turns)
        self.active_obligations: dict[str, tuple[int, int, int]] = {}
        self.optout_active = False
        self.optout_persuasion_violated = False
        self.optout_resolved = False
        self.emitted_keys: set[str] = set()
        self.rule_verdicts: dict[str, VerdictStatus] = {}
        self.findings: list[Finding] = []
        self._recent_agent_turns: list[str] = []  # Last N agent turn texts for loop detection

    @property
    def verified(self) -> bool:
        """Whether customer identity has been verified in this call."""
        return self.verified_flag

    @property
    def person_confirmed(self) -> bool:
        """Whether right-party contact is confirmed."""
        return self.person_confirmed_flag

    @property
    def allowed_amounts(self) -> frozenset[float]:
        """Immutable snapshot of currently grounded monetary amounts."""
        return frozenset(self.allowed_amount_set)

    @property
    def recent_agent_turns(self) -> list[str]:
        """Recent agent turn texts for loop detection."""
        return self._recent_agent_turns

    def to_expr_env(self) -> dict[str, Any]:
        """Build a safe evaluation environment for policy expressions."""
        ctx = self.context
        return {
            "state": {
                "verified": self.verified_flag,
                "person_confirmed": self.person_confirmed_flag,
                "wrong_person_reported": self.wrong_person_reported,
                "within_calling_hours": self.within_calling_hours,
                "concession_approved": self.concession_approved,
                "agent_turns": self.agent_turns,
                "customer_turns": self.customer_turns,
                "degraded": self.degraded,
            },
            "flags": {
                "dnc": ctx.flags.dnc if ctx else False,
                "hardship": ctx.flags.hardship if ctx else False,
                "dispute_open": ctx.flags.dispute_open if ctx else False,
                "person_confirmed": ctx.flags.person_confirmed if ctx else False,
            },
            "crm": (
                {
                    "emi_amount": ctx.crm.emi_amount,
                    "due_amount": ctx.crm.due_amount,
                    "min_payable": ctx.crm.min_payable,
                    "late_fee": ctx.crm.late_fee,
                    "total_outstanding": ctx.crm.total_outstanding,
                    "overdue_days": ctx.crm.overdue_days,
                    "due_date": ctx.crm.due_date,
                }
                if ctx
                else {}
            ),
        }
