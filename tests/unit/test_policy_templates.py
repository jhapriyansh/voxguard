"""Unit tests for rule template compilation, default P0 pack, and rule fixtures."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from voxguard.cli import EXIT_OK, main
from voxguard.policy import compile_pack, lint_policy_file, load_policy_pack
from voxguard.policy.lint import DEFAULT_PACK_REL
from voxguard.schema.builders import ValidationConfig
from voxguard.schema.validation import parse_event_dict

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
EXPECTED_P0_IDS = frozenset(
    {
        "R-001",
        "R-002",
        "R-010",
        "R-011",
        "R-012",
        "R-014",
        "R-024",
        "R-030",
        "R-032",
        "R-040",
        "R-041",
        "R-042",
        "R-050",
    }
)


@pytest.mark.quick
def test_default_pack_lints_compiles_and_has_all_p0_rules() -> None:
    pack_path = REPO_ROOT / DEFAULT_PACK_REL
    res = lint_policy_file(pack_path, repo_root=REPO_ROOT)
    assert res.ok, f"Lint failed: {res.issues}"
    assert res.pack is not None
    assert {r.id for r in res.pack.rules} >= EXPECTED_P0_IDS

    compiled = compile_pack(load_policy_pack(pack_path))
    assert len(compiled.rules) == len(res.pack.rules)
    assert compiled.start_hour == 8
    assert compiled.end_hour == 19
    assert main(["policy-lint", "--pack", str(pack_path), "--repo-root", str(REPO_ROOT)]) == EXIT_OK


@pytest.mark.quick
def test_all_rule_fixtures_have_valid_canonical_events() -> None:
    pack = load_policy_pack(REPO_ROOT / DEFAULT_PACK_REL)
    now = datetime(2026, 12, 4, 0, 0, tzinfo=UTC)
    for rule in pack.rules:
        for rel in (*rule.fixtures.positive, *rule.fixtures.negative):
            data = json.loads((REPO_ROOT / rel).read_text(encoding="utf-8"))
            assert data["rule_id"] == rule.id
            assert data["expected_rule_verdict"] in {"PASS", "VIOLATION"}
            assert isinstance(data["events"], list) and len(data["events"]) >= 2
            cfg = ValidationConfig(reference_now=now)
            for raw_ev in data["events"]:
                vr = parse_event_dict(raw_ev, config=cfg)
                assert vr.ok, f"Invalid event in {rel}: {vr.dead_letter}"
