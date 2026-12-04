"""Scenario definitions for synthetic call generation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class Scenario:
    """A call scenario with its configuration."""

    name: str
    description: str
    stages: list[str]
    typical_duration_seconds: tuple[int, int]  # min, max
    typical_turns: tuple[int, int]  # min, max
    customer_personas: list[str]
    violation_probability: float  # 0.0 to 1.0


# Scenario definitions matching Spec 5.13
SCENARIOS: dict[str, Scenario] = {
    "emi_reminder": Scenario(
        name="emi_reminder",
        description="Standard EMI reminder call",
        stages=["opening", "verification", "disclosure", "negotiation", "resolution", "close"],
        typical_duration_seconds=(120, 300),
        typical_turns=(6, 12),
        customer_personas=["cooperative", "confused", "distressed", "wrong_person"],
        violation_probability=0.15,
    ),
    "promise_to_pay": Scenario(
        name="promise_to_pay",
        description="Customer promises to pay",
        stages=["opening", "verification", "disclosure", "negotiation", "resolution", "close"],
        typical_duration_seconds=(180, 420),
        typical_turns=(8, 16),
        customer_personas=["cooperative", "distressed"],
        violation_probability=0.20,
    ),
    "dispute": Scenario(
        name="dispute",
        description="Customer raises a dispute",
        stages=["opening", "verification", "disclosure", "negotiation", "resolution", "close"],
        typical_duration_seconds=(240, 480),
        typical_turns=(10, 20),
        customer_personas=["hostile", "dispute_raiser"],
        violation_probability=0.25,
    ),
    "hardship": Scenario(
        name="hardship",
        description="Customer claims financial hardship",
        stages=["opening", "verification", "disclosure", "negotiation", "resolution", "close"],
        typical_duration_seconds=(300, 600),
        typical_turns=(12, 24),
        customer_personas=["distressed", "cooperative"],
        violation_probability=0.20,
    ),
    "wrong_person": Scenario(
        name="wrong_person",
        description="Customer indicates they are not the intended account holder",
        stages=["opening", "verification", "disclosure", "negotiation", "resolution", "close"],
        typical_duration_seconds=(120, 300),
        typical_turns=(6, 12),
        customer_personas=["wrong_person"],
        violation_probability=0.30,
    ),
    "callback_request": Scenario(
        name="callback_request",
        description="Customer requests a callback",
        stages=["opening", "verification", "disclosure", "negotiation", "resolution", "close"],
        typical_duration_seconds=(120, 240),
        typical_turns=(6, 10),
        customer_personas=["cooperative", "distressed"],
        violation_probability=0.10,
    ),
    "opt_out": Scenario(
        name="opt_out",
        description="Customer opts out / requests do-not-call",
        stages=["opening", "verification", "disclosure", "negotiation", "resolution", "close"],
        typical_duration_seconds=(120, 240),
        typical_turns=(6, 10),
        customer_personas=["optout_requester", "hostile"],
        violation_probability=0.20,
    ),
    "kyc": Scenario(
        name="kyc",
        description="KYC verification call",
        stages=["opening", "verification", "disclosure", "close"],
        typical_duration_seconds=(60, 180),
        typical_turns=(4, 8),
        customer_personas=["cooperative", "confused"],
        violation_probability=0.15,
    ),
}


def get_scenario(name: str) -> Scenario:
    """Get a scenario by name."""
    if name not in SCENARIOS:
        raise ValueError(f"Unknown scenario: {name}")
    return SCENARIOS[name]


def list_scenarios() -> list[str]:
    """List all available scenario names."""
    return list(SCENARIOS.keys())


def scenario_to_dict(scenario: Scenario) -> dict[str, Any]:
    """Convert a scenario to a dictionary."""
    return {
        "name": scenario.name,
        "description": scenario.description,
        "stages": scenario.stages,
        "typical_duration_seconds": scenario.typical_duration_seconds,
        "typical_turns": scenario.typical_turns,
        "customer_personas": scenario.customer_personas,
        "violation_probability": scenario.violation_probability,
    }
