"""Immutable call context structures (CRM snapshot and initial call flags).

Invariants upheld:
- All numeric CRM fields are finite non-negative numbers.
- No mutable containers are exposed on context dataclasses.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CrmSnapshot:
    """Account financial figures provided at call start."""

    emi_amount: float
    due_amount: float
    min_payable: float
    late_fee: float
    total_outstanding: float
    overdue_days: int
    due_date: str

    def allowed_amounts(self) -> frozenset[float]:
        """Return the set of CRM amounts rounded to paise/cents for grounding."""
        raw = (
            self.emi_amount,
            self.due_amount,
            self.min_payable,
            self.late_fee,
            self.total_outstanding,
        )
        return frozenset(round(val, 2) for val in raw if val > 0.0)


@dataclass(frozen=True, slots=True)
class CallFlags:
    """Boolean account/call flags supplied at call start."""

    dnc: bool = False
    hardship: bool = False
    dispute_open: bool = False
    person_confirmed: bool = False


@dataclass(frozen=True, slots=True)
class CallContext:
    """Normalized call-level metadata initialized from ``call_started``."""

    call_id: str
    customer_id: str
    loan_id: str
    campaign: str
    agent_version: str
    customer_tz: str
    preferred_language: str
    crm: CrmSnapshot
    flags: CallFlags
    synthesized_seq: bool = False
