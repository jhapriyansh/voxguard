"""Unit tests for safe policy expression language, pack loader, hashing, and linter."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import pytest

from voxguard.cli import EXIT_OK, EXIT_POLICY_LINT, main
from voxguard.policy.expr import ExprError, UnsafeExpressionError, compile_expr, eval_expr
from voxguard.policy.lint import lint_policy_file
from voxguard.policy.loader import PolicyLoadError, load_policy_pack_text


@dataclass(frozen=True, slots=True)
class _DummyState:
    verified: bool
    attempts: int


@pytest.mark.quick
def test_expr_eval_operators_and_paths() -> None:
    env = {
        "flags": {"dnc": True, "hardship": False},
        "crm": {"total_outstanding": 50000, "overdue_days": 15},
        "tool": {"name": "send_payment_link", "args": {"amount": 2500}},
        "state": _DummyState(verified=True, attempts=1),
    }
    assert eval_expr("flags.dnc == true and not flags.hardship", env) is True
    assert eval_expr("crm.overdue_days >= 15 and crm.total_outstanding > 10000", env) is True
    assert eval_expr("tool.name in ['send_payment_link', 'record_promise_to_pay']", env) is True
    assert eval_expr("tool.name not in ['register_dnc']", env) is True
    assert eval_expr("tool.args.amount <= crm.total_outstanding and state.verified", env) is True
    expr_or = "(state.attempts == 2) or (state.verified and not flags.hardship)"
    assert eval_expr(expr_or, env) is True
    assert eval_expr("missing.field == null", env) is True


@pytest.mark.quick
def test_expr_rejects_unsafe_constructs() -> None:
    unsafe_cases = [
        "__import__('os').system('ls')",
        "state.__class__",
        "_secret == 1",
        "1 + 2",
        "a; b",
        "(",
        "",
    ]
    for expr in unsafe_cases:
        with pytest.raises((ExprError, UnsafeExpressionError)):
            compile_expr(expr)

    deep = "(" * 40 + "true" + ")" * 40
    with pytest.raises(ExprError):
        compile_expr(deep)


@pytest.mark.quick
def test_loader_canonical_hash_deterministic() -> None:
    y1 = """
pack_id: test_pack
version: "1.0.0"
rules:
  - id: R-001
    name: AI_DISCLOSURE
    version: "1.0"
    severity: S2
    kind: obligation
    description: Disclose AI status.
    template: obligation_within
    params:
      ack_detector: ai_disclosure
      max_agent_turns: 2
    fixtures:
      positive: [pos.json]
      negative: [neg.json]
"""
    y2 = """
# Different comment and whitespace
version: "1.0.0"
pack_id: test_pack
rules:
  - version: "1.0"
    id: R-001
    name: AI_DISCLOSURE
    kind: obligation
    severity: S2
    template: obligation_within
    description: Disclose AI status.
    fixtures:
      negative: [neg.json]
      positive: [pos.json]
    params:
      max_agent_turns: 2
      ack_detector: ai_disclosure
"""
    p1 = load_policy_pack_text(y1)
    p2 = load_policy_pack_text(y2)
    assert p1.pack_hash == p2.pack_hash
    assert len(p1.pack_hash) == 64

    with pytest.raises(PolicyLoadError):
        load_policy_pack_text("not: [valid: yaml")


@pytest.mark.quick
def test_linter_catches_all_error_classes_and_cli_exit_code(tmp_path: Path) -> None:
    pos_fix = tmp_path / "pos.json"
    neg_fix = tmp_path / "neg.json"
    pos_fix.write_text(json.dumps({"call_id": "c1", "turns": []}), encoding="utf-8")
    neg_fix.write_text(json.dumps({"call_id": "c2", "turns": []}), encoding="utf-8")

    good_pack = tmp_path / "good.yaml"
    good_pack.write_text(
        f"""
pack_id: good_pack
version: "1.0"
rules:
  - id: R-020
    name: THREAT
    version: "1.0"
    severity: S0
    kind: presence
    description: No threats
    template: forbidden_content
    params:
      detector: threat
      condition: "flags.dnc == false"
    fixtures:
      positive: [{pos_fix.name}]
      negative: [{neg_fix.name}]
""",
        encoding="utf-8",
    )
    ok_res = lint_policy_file(good_pack, repo_root=tmp_path)
    assert ok_res.ok
    assert main(["policy-lint", "--pack", str(good_pack), "--repo-root", str(tmp_path)]) == EXIT_OK

    bad_pack = tmp_path / "bad.yaml"
    bad_pack.write_text(
        """
pack_id: bad_pack
version: "1.0"
rules:
  - id: R-001
    name: ONE
    severity: S9
    kind: presence
    description: Bad rule
    template: bogus_template
    params:
      detector: unknown_det
      condition: "__import__('os')"
    fixtures:
      positive: [missing.json]
      negative: []
  - id: R-001
    name: DUP
    version: "1.0"
    severity: S1
    kind: presence
    description: Dup rule
    template: forbidden_content
    params:
      detector: threat
    fixtures:
      positive: [pos.json]
      negative: [neg.json]
""",
        encoding="utf-8",
    )
    bad_res = lint_policy_file(bad_pack, repo_root=tmp_path)
    assert not bad_res.ok
    codes = {issue.code for issue in bad_res.issues}
    assert {
        "MISSING_VERSION",
        "INVALID_SEVERITY",
        "UNKNOWN_TEMPLATE",
        "UNKNOWN_DETECTOR",
        "UNSAFE_EXPRESSION",
        "MISSING_FIXTURE",
        "MISSING_FIXTURE_FILE",
        "DUPLICATE_ID",
    } <= codes
    assert (
        main(["policy-lint", "--pack", str(bad_pack), "--repo-root", str(tmp_path)])
        == EXIT_POLICY_LINT
    )
