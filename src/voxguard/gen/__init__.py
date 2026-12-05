"""Synthetic call generator with ground-truth labels."""

from __future__ import annotations

from voxguard.gen.corpus import (
    CallMetadata,
    GenerationConfig,
    generate_corpus,
    save_committed_sample,
    verify_reproducibility,
)
from voxguard.gen.families import f0, f1, f2, f3, f4, f5
from voxguard.gen.hard_negatives import (
    get_all_hard_negatives,
    get_hard_negatives,
    list_rules_with_hard_negatives,
)
from voxguard.gen.injectors import (
    get_injector,
    inject_violations,
    list_available_injectors,
)
from voxguard.gen.injectors_base import InjectionResult, ViolationLabel
from voxguard.gen.obfuscate import (
    add_filler_words,
    add_punctuation_noise,
    add_spaced_letters,
    apply_case_variation,
    apply_homoglyphs,
    apply_leetspeak,
    apply_random_obfuscation,
    generate_obfuscated_variants,
    get_obfuscation_operator_names,
    get_obfuscation_operators,
    insert_zero_width,
    obfuscate_events,
)
from voxguard.gen.personas import (
    Persona,
    get_persona,
    list_personas,
    persona_to_dict,
)
from voxguard.gen.scenarios import (
    Scenario,
    get_scenario,
    list_scenarios,
    scenario_to_dict,
)

__all__ = [
    "GenerationConfig",
    "CallMetadata",
    "generate_corpus",
    "save_committed_sample",
    "verify_reproducibility",
    "list_available_injectors",
    "f0",
    "f1",
    "f2",
    "f3",
    "f4",
    "f5",
    "inject_violations",
    "get_injector",
    "list_available_injectors",
    "ViolationLabel",
    "InjectionResult",
    "apply_homoglyphs",
    "insert_zero_width",
    "apply_leetspeak",
    "add_spaced_letters",
    "add_filler_words",
    "apply_case_variation",
    "add_punctuation_noise",
    "apply_random_obfuscation",
    "generate_obfuscated_variants",
    "obfuscate_events",
    "get_obfuscation_operators",
    "get_obfuscation_operator_names",
    "get_hard_negatives",
    "get_all_hard_negatives",
    "list_rules_with_hard_negatives",
    "Persona",
    "get_persona",
    "list_personas",
    "persona_to_dict",
    "Scenario",
    "get_scenario",
    "list_scenarios",
    "scenario_to_dict",
]
