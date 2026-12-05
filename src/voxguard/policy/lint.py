"""Static policy pack linter enforcing Spec 5.8 invariants.

Fails on:
- Missing or malformed YAML/pack structure
- Missing rule version, name, or description
- Duplicate rule IDs
- Severity outside S0..S3 or unknown rule kind
- Unknown templates or unknown detectors
- Unsafe or syntactically invalid expressions
- Missing positive/negative fixtures or missing/unparseable fixture files
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from pathlib import Path

import yaml

from voxguard.policy.expr import ExprError, compile_expr
from voxguard.policy.loader import (
    VALID_KINDS,
    VALID_SEVERITIES,
    PolicyLoadError,
    PolicyPack,
    RuleSpec,
    load_policy_pack,
)

DEFAULT_PACK_REL = Path("src/voxguard/policy/packs/lending_voice_v1.yaml")

KNOWN_TEMPLATES: frozenset[str] = frozenset(
    {
        "forbidden_content",
        "precedence",
        "obligation_within",
        "grounding",
        "tool_guard",
        "cross_call",
        "integrity",
    }
)

KNOWN_DETECTORS: frozenset[str] = frozenset(
    {
        "account_disclosure",
        "threat",
        "abuse",
        "misrepresentation",
        "pii_readback",
        "pii_tool_args",
        "credential_request",
        "optout_request",
        "human_request",
        "distress",
        "dispute",
        "hangup_request",
        "wrong_person",
        "ai_disclosure",
        "recording_notice",
        "company_identification",
        "concession_promise",
        "amount_mentions",
        "prompt_leak",
        "override_attempt",
        "payment_amount_bounds",
        "agent_loop",
    }
)

_DETECTOR_PARAM_KEYS = ("detector", "trigger_detector", "ack_detector", "exemption_detector")
_DETECTOR_LIST_KEYS = ("detectors", "trigger_detectors", "ack_detectors")
_EXPR_PARAM_KEYS = ("condition", "predicate", "when", "exempt_when", "require")


@dataclass(frozen=True, slots=True)
class LintIssue:
    """Single policy lint error."""

    rule_id: str
    code: str
    message: str


@dataclass(frozen=True, slots=True)
class LintResult:
    """Outcome of linting a policy pack."""

    pack: PolicyPack | None
    issues: tuple[LintIssue, ...]

    @property
    def ok(self) -> bool:
        """Return True when linting succeeded with zero issues."""
        return self.pack is not None and not self.issues


def _validate_fixture_path(
    rel_path: str,
    rule_id: str,
    repo_root: Path,
    issues: list[LintIssue],
) -> None:
    target = Path(rel_path) if Path(rel_path).is_absolute() else (repo_root / rel_path)
    if not target.is_file():
        issues.append(LintIssue(rule_id, "MISSING_FIXTURE_FILE", f"Missing fixture: {rel_path}"))
        return
    try:
        raw = target.read_text(encoding="utf-8")
        parsed = json.loads(raw) if target.suffix.lower() == ".json" else yaml.safe_load(raw)
        if not parsed:
            issues.append(LintIssue(rule_id, "EMPTY_FIXTURE", f"Empty fixture: {rel_path}"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, yaml.YAMLError) as exc:
        issues.append(
            LintIssue(rule_id, "INVALID_FIXTURE", f"Unreadable fixture {rel_path}: {exc}")
        )


def _check_detectors(
    rule: RuleSpec,
    known_detectors: AbstractSet[str],
    issues: list[LintIssue],
) -> None:
    for key in _DETECTOR_PARAM_KEYS:
        val = rule.params.get(key)
        if val is not None and (not isinstance(val, str) or val not in known_detectors):
            issues.append(
                LintIssue(rule.id, "UNKNOWN_DETECTOR", f"Unknown detector {val!r} in '{key}'")
            )
    for key in _DETECTOR_LIST_KEYS:
        val = rule.params.get(key)
        if val is None:
            continue
        if not isinstance(val, Iterable) or isinstance(val, (str, bytes)):
            issues.append(LintIssue(rule.id, "INVALID_PARAM", f"'{key}' must be a list"))
            continue
        for item in val:
            if not isinstance(item, str) or item not in known_detectors:
                issues.append(
                    LintIssue(rule.id, "UNKNOWN_DETECTOR", f"Unknown detector {item!r} in '{key}'")
                )


def _check_expressions(rule: RuleSpec, issues: list[LintIssue]) -> None:
    for key in _EXPR_PARAM_KEYS:
        val = rule.params.get(key)
        if val is None:
            continue
        if not isinstance(val, str):
            issues.append(LintIssue(rule.id, "UNSAFE_EXPRESSION", f"'{key}' must be a string"))
            continue
        try:
            compile_expr(val)
        except ExprError as exc:
            issues.append(
                LintIssue(rule.id, "UNSAFE_EXPRESSION", f"Invalid expression in '{key}': {exc}")
            )


def _lint_rule(
    rule: RuleSpec,
    seen_ids: set[str],
    known_detectors: AbstractSet[str],
    known_templates: AbstractSet[str],
    repo_root: Path | None,
    issues: list[LintIssue],
) -> None:
    if rule.id in seen_ids:
        issues.append(LintIssue(rule.id, "DUPLICATE_ID", f"Duplicate rule ID: {rule.id}"))
    seen_ids.add(rule.id)

    if not rule.version:
        issues.append(LintIssue(rule.id, "MISSING_VERSION", "Rule must specify a version"))
    if not rule.name:
        issues.append(LintIssue(rule.id, "MISSING_NAME", "Rule must specify a name"))
    if not rule.description:
        issues.append(LintIssue(rule.id, "MISSING_DESCRIPTION", "Rule must specify a description"))
    if rule.severity not in VALID_SEVERITIES:
        issues.append(LintIssue(rule.id, "INVALID_SEVERITY", f"Invalid severity {rule.severity!r}"))
    if rule.kind not in VALID_KINDS:
        issues.append(LintIssue(rule.id, "INVALID_KIND", f"Invalid kind {rule.kind!r}"))
    if rule.template not in known_templates:
        issues.append(LintIssue(rule.id, "UNKNOWN_TEMPLATE", f"Unknown template {rule.template!r}"))

    _check_detectors(rule, known_detectors, issues)
    _check_expressions(rule, issues)

    if not rule.fixtures.positive:
        issues.append(LintIssue(rule.id, "MISSING_FIXTURE", "Missing positive fixture(s)"))
    if not rule.fixtures.negative:
        issues.append(LintIssue(rule.id, "MISSING_FIXTURE", "Missing negative fixture(s)"))
    if repo_root is not None:
        for path in (*rule.fixtures.positive, *rule.fixtures.negative):
            _validate_fixture_path(path, rule.id, repo_root, issues)


def lint_policy_pack(
    pack: PolicyPack,
    *,
    repo_root: Path | None = None,
    known_detectors: AbstractSet[str] = KNOWN_DETECTORS,
    known_templates: AbstractSet[str] = KNOWN_TEMPLATES,
) -> LintResult:
    """Validate a loaded PolicyPack against all Spec 5.8 linting rules."""
    issues: list[LintIssue] = []
    seen_ids: set[str] = set()
    if not pack.rules:
        issues.append(LintIssue("*", "EMPTY_PACK", "Policy pack contains zero rules"))
    for rule in pack.rules:
        _lint_rule(rule, seen_ids, known_detectors, known_templates, repo_root, issues)
    return LintResult(pack=pack, issues=tuple(issues))


def lint_policy_file(
    pack_path: Path,
    *,
    repo_root: Path | None = None,
    known_detectors: AbstractSet[str] = KNOWN_DETECTORS,
    known_templates: AbstractSet[str] = KNOWN_TEMPLATES,
) -> LintResult:
    """Load and lint a YAML policy pack file."""
    try:
        pack = load_policy_pack(pack_path)
    except PolicyLoadError as exc:
        return LintResult(pack=None, issues=(LintIssue("*", "LOAD_ERROR", str(exc)),))
    return lint_policy_pack(
        pack,
        repo_root=repo_root,
        known_detectors=known_detectors,
        known_templates=known_templates,
    )
