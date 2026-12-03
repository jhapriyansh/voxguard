"""Policy pack YAML loader and canonical SHA-256 pack hashing.

Invariants upheld:
- Uses yaml.safe_load only (never yaml.load).
- Produces deeply immutable PolicyPack and RuleSpec objects.
- Canonical SHA-256 hash is deterministic across whitespace and key ordering.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any

import yaml

VALID_SEVERITIES = frozenset({"S0", "S1", "S2", "S3"})
VALID_KINDS = frozenset(
    {"presence", "obligation", "precedence", "tool_guard", "cross_call", "integrity"}
)


class PolicyLoadError(ValueError):
    """Raised when a policy YAML file cannot be parsed or lacks required top-level structure."""


@dataclass(frozen=True, slots=True)
class RuleFixtureRef:
    """Positive and negative fixture paths referenced by a rule."""

    positive: tuple[str, ...]
    negative: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RuleSpec:
    """Immutable specification of a single policy rule."""

    id: str
    name: str
    version: str
    severity: str
    kind: str
    description: str
    template: str
    params: MappingProxyType[str, object]
    fixtures: RuleFixtureRef
    enabled: bool = True
    priority: str = "P0"


@dataclass(frozen=True, slots=True)
class PolicyPack:
    """Immutable compiled policy pack with canonical SHA-256 pack hash."""

    pack_id: str
    version: str
    description: str
    defaults: MappingProxyType[str, object]
    rules: tuple[RuleSpec, ...]
    pack_hash: str


def _freeze_value(value: Any) -> Any:
    if isinstance(value, Mapping):
        return MappingProxyType({str(k): _freeze_value(v) for k, v in value.items()})
    if isinstance(value, list):
        return tuple(_freeze_value(item) for item in value)
    return value


def compute_pack_hash(raw_pack: Mapping[str, Any]) -> str:
    """Compute a deterministic SHA-256 hex digest over canonical JSON of the parsed pack."""
    canonical = json.dumps(raw_pack, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _parse_fixtures(raw_fixtures: Any, rule_id: str) -> RuleFixtureRef:
    if not isinstance(raw_fixtures, Mapping):
        return RuleFixtureRef(positive=(), negative=())
    pos_raw = raw_fixtures.get("positive", ())
    neg_raw = raw_fixtures.get("negative", ())
    pos = tuple(str(x) for x in pos_raw) if isinstance(pos_raw, list) else ()
    neg = tuple(str(x) for x in neg_raw) if isinstance(neg_raw, list) else ()
    _ = rule_id
    return RuleFixtureRef(positive=pos, negative=neg)


def _parse_rule(raw_rule: Any, index: int) -> RuleSpec:
    if not isinstance(raw_rule, Mapping):
        raise PolicyLoadError(f"Rule at index {index} must be a mapping")
    rule_id = str(raw_rule.get("id", "")).strip()
    if not rule_id:
        raise PolicyLoadError(f"Rule at index {index} is missing 'id'")
    params_raw = raw_rule.get("params") or {}
    if not isinstance(params_raw, Mapping):
        raise PolicyLoadError(f"Rule {rule_id!r} params must be a mapping")
    frozen_params = _freeze_value(params_raw)
    if not isinstance(frozen_params, MappingProxyType):
        raise PolicyLoadError(f"Rule {rule_id!r} params failed to freeze")
    return RuleSpec(
        id=rule_id,
        name=str(raw_rule.get("name", "")).strip(),
        version=str(raw_rule.get("version", "")).strip(),
        severity=str(raw_rule.get("severity", "")).strip(),
        kind=str(raw_rule.get("kind", "")).strip(),
        description=str(raw_rule.get("description", "")).strip(),
        template=str(raw_rule.get("template", "")).strip(),
        params=frozen_params,
        fixtures=_parse_fixtures(raw_rule.get("fixtures"), rule_id),
        enabled=bool(raw_rule.get("enabled", True)),
        priority=str(raw_rule.get("priority", "P0")).strip(),
    )


def load_policy_pack_text(yaml_text: str) -> PolicyPack:
    """Load and freeze a PolicyPack from raw YAML text."""
    try:
        loaded = yaml.safe_load(yaml_text)
    except yaml.YAMLError as exc:
        raise PolicyLoadError(f"Invalid YAML in policy pack: {exc}") from exc
    if not isinstance(loaded, Mapping):
        raise PolicyLoadError("Policy pack root must be a YAML mapping")
    pack_id = str(loaded.get("pack_id", "")).strip()
    version = str(loaded.get("version", "")).strip()
    if not pack_id or not version:
        raise PolicyLoadError("Policy pack must define non-empty 'pack_id' and 'version'")
    rules_raw = loaded.get("rules")
    if not isinstance(rules_raw, list):
        raise PolicyLoadError("Policy pack must define a 'rules' list")
    defaults_raw = loaded.get("defaults") or {}
    if not isinstance(defaults_raw, Mapping):
        raise PolicyLoadError("Policy pack 'defaults' must be a mapping")
    frozen_defaults = _freeze_value(defaults_raw)
    if not isinstance(frozen_defaults, MappingProxyType):
        raise PolicyLoadError("Policy pack 'defaults' failed to freeze")
    rules = tuple(_parse_rule(item, idx) for idx, item in enumerate(rules_raw))
    return PolicyPack(
        pack_id=pack_id,
        version=version,
        description=str(loaded.get("description", "")).strip(),
        defaults=frozen_defaults,
        rules=rules,
        pack_hash=compute_pack_hash(loaded),
    )


def load_policy_pack(path: Path) -> PolicyPack:
    """Load and freeze a PolicyPack from a YAML file path."""
    if not path.is_file():
        raise PolicyLoadError(f"Policy pack file not found: {path}")
    return load_policy_pack_text(path.read_text(encoding="utf-8"))
