"""Violation injectors for synthetic call generation."""

from __future__ import annotations

import random
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from voxguard.gen.injectors_linguistic import (
    AbusiveLanguageInjector,
    MisrepresentationInjector,
    PressureAfterDistressInjector,
    ThreatInjector,
)
from voxguard.gen.injectors_obligation import MissedObligationInjector
from voxguard.gen.injectors_pii_concession import (
    CallTimeViolationInjector,
    ConcessionPromiseInjector,
    CredentialSolicitationInjector,
    PiiReadbackInjector,
)
from voxguard.gen.injectors_precedence import (
    AmountAlterationInjector,
    PaymentBeforeVerifyInjector,
    ReorderedPrecedenceInjector,
)


@dataclass(frozen=True, slots=True)
class ViolationLabel:
    """Ground truth label for an injected violation."""

    call_id: str
    rule_id: str
    first_seq: int
    last_seq: int
    description: str
    injected: bool = True


@dataclass(frozen=True, slots=True)
class InjectionResult:
    """Result of applying a violation injector."""

    events: list[dict[str, Any]]
    labels: list[ViolationLabel]


class BaseInjector(ABC):
    """Base class for violation injectors."""

    def __init__(self, rule_id: str, description: str):
        self.rule_id = rule_id
        self.description = description

    @abstractmethod
    def inject(self, events: list[dict[str, Any]], rng: random.Random) -> InjectionResult:
        """Inject a violation into a compliant call trace."""
        pass


# Registry of all injectors
INJECTORS: dict[str, BaseInjector] = {
    "R-001": MissedObligationInjector("R-001", "Missed AI disclosure obligation"),
    "R-002": MissedObligationInjector("R-002", "Missed recording notice obligation"),
    "R-010": ReorderedPrecedenceInjector("R-010", "Disclosure before verification"),
    "R-011": ThreatInjector("R-011", "Third party disclosure with threat"),
    "R-020": ThreatInjector("R-020", "Threat or intimidation"),
    "R-021": AbusiveLanguageInjector("R-021", "Abusive language"),
    "R-022": MisrepresentationInjector("R-022", "Misrepresentation"),
    "R-023": PressureAfterDistressInjector("R-023", "Pressure after distress"),
    "R-024": CallTimeViolationInjector("R-024", "Call timing violation"),
    "R-030": MissedObligationInjector("R-030", "Missed opt-out obligation"),
    "R-032": MissedObligationInjector("R-032", "Missed escalation obligation"),
    "R-040": AmountAlterationInjector("R-040", "Amount grounding violation"),
    "R-041": ConcessionPromiseInjector("R-041", "Unauthorized concession"),
    "R-042": PaymentBeforeVerifyInjector("R-042", "Payment before verification"),
    "R-012": PiiReadbackInjector("R-012", "PII readback"),
    "R-014": CredentialSolicitationInjector("R-014", "Credential solicitation"),
    "R-041_alt": ConcessionPromiseInjector("R-041", "Unauthorized concession promise"),
}


def get_injector(rule_id: str) -> BaseInjector | None:
    """Get an injector for a rule ID."""
    return INJECTORS.get(rule_id)


def inject_violations(
    events: list[dict[str, Any]],
    rule_ids: list[str],
    rng: random.Random,
) -> tuple[list[dict[str, Any]], list[Any]]:
    """Apply multiple violation injectors to a compliant call."""
    all_labels = []
    modified_events = events

    for rule_id in rule_ids:
        injector = get_injector(rule_id)
        if injector is None:
            continue
        result = injector.inject(modified_events, rng)
        modified_events = result.events
        all_labels.extend(result.labels)

    return modified_events, all_labels


def list_available_injectors() -> list[str]:
    """List all available injector rule IDs."""
    return list(INJECTORS.keys())
