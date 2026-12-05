"""Detector registry, match model, and structural/P0 compliance detectors."""

from __future__ import annotations

from voxguard.detectors.lexical import register_lexical_detectors
from voxguard.detectors.registry import (
    CallStateView,
    DetectorFn,
    DetectorRegistry,
    DetectorSpec,
    Match,
    build_default_registry,
)
from voxguard.detectors.structural import register_structural_detectors

__all__ = [
    "CallStateView",
    "DetectorFn",
    "DetectorRegistry",
    "DetectorSpec",
    "Match",
    "build_default_registry",
    "register_structural_detectors",
    "register_lexical_detectors",
]
