"""Policy rule template compilation and parameter validation.

Compiles a PolicyPack into immutable CompiledRule structures with pre-compiled
safe ExprNode predicates so evaluation runs with zero runtime parsing overhead.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from voxguard.policy.expr import ExprNode, compile_expr
from voxguard.policy.loader import PolicyPack, RuleSpec


@dataclass(frozen=True, slots=True)
class CompiledRule:
    """Policy rule with pre-compiled expression predicates."""

    spec: RuleSpec
    condition_expr: ExprNode | None
    require_expr: ExprNode | None
    exempt_expr: ExprNode | None


@dataclass(frozen=True, slots=True)
class CompiledPack:
    """Compiled PolicyPack ready for streaming and oracle evaluation."""

    pack: PolicyPack
    rules: tuple[CompiledRule, ...]
    start_hour: int
    end_hour: int
    max_events: int
    max_duration_seconds: float


def _opt_expr(rule: RuleSpec, key: str) -> ExprNode | None:
    raw = rule.params.get(key)
    if raw is None:
        return None
    if not isinstance(raw, str):
        raise ValueError(f"Rule {rule.id} param {key!r} must be a string expression")
    return compile_expr(raw)


def _int_default(defaults: dict[str, Any] | Any, key: str, fallback: int) -> int:
    val = defaults.get(key, fallback)
    return int(val) if isinstance(val, (int, float)) else fallback


def _float_default(defaults: dict[str, Any] | Any, key: str, fallback: float) -> float:
    val = defaults.get(key, fallback)
    return float(val) if isinstance(val, (int, float)) else fallback


def compile_rule(rule: RuleSpec) -> CompiledRule:
    """Compile expression predicates inside a single RuleSpec."""
    cond = _opt_expr(rule, "condition") or _opt_expr(rule, "when")
    req = _opt_expr(rule, "require") or _opt_expr(rule, "predicate")
    exempt = _opt_expr(rule, "exempt_when")
    return CompiledRule(
        spec=rule,
        condition_expr=cond,
        require_expr=req,
        exempt_expr=exempt,
    )


def compile_pack(pack: PolicyPack) -> CompiledPack:
    """Compile all enabled rules and pack defaults into a CompiledPack."""
    compiled_rules = tuple(compile_rule(rule) for rule in pack.rules if rule.enabled)
    return CompiledPack(
        pack=pack,
        rules=compiled_rules,
        start_hour=_int_default(pack.defaults, "calling_hours_start", 8),
        end_hour=_int_default(pack.defaults, "calling_hours_end", 19),
        max_events=_int_default(pack.defaults, "max_events_per_call", 500),
        max_duration_seconds=_float_default(pack.defaults, "max_call_duration_seconds", 3600.0),
    )
