"""Corpus assembly for synthetic call generation with ground-truth labels."""

from __future__ import annotations

from voxguard.gen.corpus_config import (
    INTENT_SEQUENCE,
    CallMetadata,
    GenerationConfig,
    _deterministic_seed,
)
from voxguard.gen.corpus_events import _generate_call as _generate_call_helper
from voxguard.gen.corpus_generation import (
    generate_corpus,
    save_committed_sample,
    verify_reproducibility,
)

__all__ = [
    "GenerationConfig",
    "CallMetadata",
    "INTENT_SEQUENCE",
    "generate_corpus",
    "save_committed_sample",
    "verify_reproducibility",
    "_deterministic_seed",
    "_generate_call_helper",
]
