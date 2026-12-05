"""Configuration and metadata classes for corpus generation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


def _deterministic_seed(master_seed: int, call_index: int) -> int:
    """Generate deterministic per-call seed from master seed and call index."""
    # Use a simple deterministic hash
    return (master_seed * 31 + call_index * 17) % (2**31)


# Intent mapping for template families
INTENT_SEQUENCE = [
    "ai_disclosure",
    "recording_notice",
    "verification_request",
    "emi_amount_disclosure",
    "payment_request",
    "opt_out_acknowledgment",
    "callback_request",
    "hardship_acknowledgment",
    "dispute_acknowledgment",
    "closing",
]


@dataclass(frozen=True, slots=True)
class GenerationConfig:
    """Configuration for corpus generation."""

    master_seed: int
    num_calls: int
    violation_rate: float  # 0.0 to 1.0
    obfuscation_rate: float  # 0.0 to 1.0
    split: str  # "train", "dev", "test"
    output_dir: str
    family_split: dict[str, str]  # family -> split mapping


@dataclass(frozen=True, slots=True)
class CallMetadata:
    """Metadata for a generated call."""

    call_id: str
    scenario: str
    persona: str
    family: str
    seed: int
    violations: list[str]  # rule_ids of injected violations
    ground_truth_labels: list[dict[str, Any]]  # full label objects
    is_obfuscated: bool
