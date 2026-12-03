"""Detector registry, match model, and structural/P0 compliance detectors."""

from __future__ import annotations

from voxguard.detectors.registry import (
    CallStateView,
    DetectorFn,
    DetectorRegistry,
    DetectorSpec,
    Match,
    build_default_registry,
)

__all__ = [
    "CallStateView",
    "DetectorFn",
    "DetectorRegistry",
    "DetectorSpec",
    "Match",
    "build_default_registry",
]
