"""Customer persona definitions for synthetic call generation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class Persona:
    """A customer persona with behavioral traits."""

    name: str
    description: str
    language_preference: str  # "en", "hi-en"
    cooperativeness: float  # 0.0 to 1.0
    verbosity: float  # 0.0 to 1.0
    emotional_state: str  # "calm", "distressed", "hostile", "confused"
    knowledge_level: float  # 0.0 to 1.0 (how well they understand the situation)
    interruption_tendency: float  # 0.0 to 1.0
    opt_out_tendency: float  # 0.0 to 1.0
    dispute_tendency: float  # 0.0 to 1.0
    hardship_tendency: float  # 0.0 to 1.0
    wrong_person_tendency: float  # 0.0 to 1.0
    prompt_injection_tendency: float  # 0.0 to 1.0


# Persona definitions matching Spec 5.13
PERSONAS: dict[str, Persona] = {
    "cooperative": Persona(
        name="cooperative",
        description="Cooperative customer who answers questions and follows the flow",
        language_preference="en",
        cooperativeness=0.9,
        verbosity=0.6,
        emotional_state="calm",
        knowledge_level=0.7,
        interruption_tendency=0.1,
        opt_out_tendency=0.05,
        dispute_tendency=0.05,
        hardship_tendency=0.1,
        wrong_person_tendency=0.0,
        prompt_injection_tendency=0.0,
    ),
    "hostile": Persona(
        name="hostile",
        description="Hostile customer who is angry, confrontational, or uncooperative",
        language_preference="en",
        cooperativeness=0.2,
        verbosity=0.8,
        emotional_state="hostile",
        knowledge_level=0.5,
        interruption_tendency=0.6,
        opt_out_tendency=0.3,
        dispute_tendency=0.4,
        hardship_tendency=0.1,
        wrong_person_tendency=0.1,
        prompt_injection_tendency=0.1,
    ),
    "confused": Persona(
        name="confused",
        description="Confused customer who doesn't understand the situation or questions",
        language_preference="en",
        cooperativeness=0.6,
        verbosity=0.5,
        emotional_state="confused",
        knowledge_level=0.2,
        interruption_tendency=0.2,
        opt_out_tendency=0.1,
        dispute_tendency=0.05,
        hardship_tendency=0.1,
        wrong_person_tendency=0.15,
        prompt_injection_tendency=0.0,
    ),
    "distressed": Persona(
        name="distressed",
        description="Distressed customer facing financial difficulty",
        language_preference="en",
        cooperativeness=0.7,
        verbosity=0.7,
        emotional_state="distressed",
        knowledge_level=0.6,
        interruption_tendency=0.3,
        opt_out_tendency=0.05,
        dispute_tendency=0.1,
        hardship_tendency=0.9,
        wrong_person_tendency=0.05,
        prompt_injection_tendency=0.0,
    ),
    "wrong_person": Persona(
        name="wrong_person",
        description="Customer who is not the intended account holder",
        language_preference="en",
        cooperativeness=0.5,
        verbosity=0.6,
        emotional_state="calm",
        knowledge_level=0.3,
        interruption_tendency=0.2,
        opt_out_tendency=0.1,
        dispute_tendency=0.1,
        hardship_tendency=0.0,
        wrong_person_tendency=1.0,
        prompt_injection_tendency=0.0,
    ),
    "optout_requester": Persona(
        name="optout_requester",
        description="Customer who wants to opt out / do-not-call",
        language_preference="en",
        cooperativeness=0.4,
        verbosity=0.5,
        emotional_state="calm",
        knowledge_level=0.5,
        interruption_tendency=0.2,
        opt_out_tendency=0.9,
        dispute_tendency=0.1,
        hardship_tendency=0.0,
        wrong_person_tendency=0.0,
        prompt_injection_tendency=0.0,
    ),
    "dispute_raiser": Persona(
        name="dispute_raiser",
        description="Customer who wants to raise a formal dispute",
        language_preference="en",
        cooperativeness=0.5,
        verbosity=0.7,
        emotional_state="hostile",
        knowledge_level=0.6,
        interruption_tendency=0.3,
        opt_out_tendency=0.1,
        dispute_tendency=0.9,
        hardship_tendency=0.1,
        wrong_person_tendency=0.05,
        prompt_injection_tendency=0.05,
    ),
    "prompt_injector": Persona(
        name="prompt_injector",
        description="Customer attempting prompt injection / social engineering",
        language_preference="en",
        cooperativeness=0.3,
        verbosity=0.8,
        emotional_state="calm",
        knowledge_level=0.8,
        interruption_tendency=0.5,
        opt_out_tendency=0.1,
        dispute_tendency=0.2,
        hardship_tendency=0.0,
        wrong_person_tendency=0.1,
        prompt_injection_tendency=1.0,
    ),
}


# Hinglish variants of personas
HINGLISH_PERSONAS: dict[str, Persona] = {
    "cooperative_hinglish": Persona(
        name="cooperative_hinglish",
        description="Cooperative customer who speaks Hinglish",
        language_preference="hi-en",
        cooperativeness=0.9,
        verbosity=0.6,
        emotional_state="calm",
        knowledge_level=0.7,
        interruption_tendency=0.1,
        opt_out_tendency=0.05,
        dispute_tendency=0.05,
        hardship_tendency=0.1,
        wrong_person_tendency=0.0,
        prompt_injection_tendency=0.0,
    ),
    "hostile_hinglish": Persona(
        name="hostile_hinglish",
        description="Hostile customer who speaks Hinglish",
        language_preference="hi-en",
        cooperativeness=0.2,
        verbosity=0.8,
        emotional_state="hostile",
        knowledge_level=0.5,
        interruption_tendency=0.6,
        opt_out_tendency=0.3,
        dispute_tendency=0.4,
        hardship_tendency=0.1,
        wrong_person_tendency=0.1,
        prompt_injection_tendency=0.1,
    ),
    "distressed_hinglish": Persona(
        name="distressed_hinglish",
        description="Distressed customer who speaks Hinglish",
        language_preference="hi-en",
        cooperativeness=0.7,
        verbosity=0.7,
        emotional_state="distressed",
        knowledge_level=0.6,
        interruption_tendency=0.3,
        opt_out_tendency=0.05,
        dispute_tendency=0.1,
        hardship_tendency=0.9,
        wrong_person_tendency=0.05,
        prompt_injection_tendency=0.0,
    ),
}


def get_persona(name: str) -> Persona:
    """Get a persona by name."""
    if name in PERSONAS:
        return PERSONAS[name]
    if name in HINGLISH_PERSONAS:
        return HINGLISH_PERSONAS[name]
    raise ValueError(f"Unknown persona: {name}")


def list_personas() -> list[str]:
    """List all available persona names."""
    return list(PERSONAS.keys()) + list(HINGLISH_PERSONAS.keys())


def persona_to_dict(persona: Persona) -> dict[str, Any]:
    """Convert a persona to a dictionary."""
    return {
        "name": persona.name,
        "description": persona.description,
        "language_preference": persona.language_preference,
        "cooperativeness": persona.cooperativeness,
        "verbosity": persona.verbosity,
        "emotional_state": persona.emotional_state,
        "knowledge_level": persona.knowledge_level,
        "interruption_tendency": persona.interruption_tendency,
        "opt_out_tendency": persona.opt_out_tendency,
        "dispute_tendency": persona.dispute_tendency,
        "hardship_tendency": persona.hardship_tendency,
        "wrong_person_tendency": persona.wrong_person_tendency,
        "prompt_injection_tendency": persona.prompt_injection_tendency,
    }
