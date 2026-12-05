"""Base classes for violation injectors."""

from __future__ import annotations

import random
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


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
