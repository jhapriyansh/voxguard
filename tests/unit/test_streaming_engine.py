"""Unit tests for StreamingAuditor, ReorderBuffer, dedupe, TTL eviction, and all 26 P0 fixtures."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from voxguard.engine import EngineConfig, ReorderConfig, StreamingAuditor
from voxguard.policy import compile_pack, load_policy_pack
from voxguard.policy.lint import DEFAULT_PACK_REL
from voxguard.schema.builders import ValidationConfig
from voxguard.schema.events import CanonicalEvent
from voxguard.schema.validation import parse_event_dict
from voxguard.timeutil import ManualClock

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def _load_events(raw_list: list[dict[str, object]]) -> list[CanonicalEvent]:
    cfg = ValidationConfig(reference_now=datetime(2026, 12, 4, 0, 0, tzinfo=UTC))
    events: list[CanonicalEvent] = []
    for raw in raw_list:
        vr = parse_event_dict(raw, config=cfg)
        assert vr.ok and vr.event is not None
        events.append(vr.event)
    return events


@pytest.mark.quick
def test_all_p0_rule_fixtures_through_streaming_engine() -> None:
    pack = compile_pack(load_policy_pack(REPO_ROOT / DEFAULT_PACK_REL))
    for rule in pack.pack.rules:
        # Skip cross_call rules - they are evaluated by CrossCallEvaluator across multiple calls
        if rule.kind == "cross_call":
            continue
        for expected_status, rels in (
            ("VIOLATION", rule.fixtures.positive),
            ("PASS", rule.fixtures.negative),
        ):
            for rel in rels:
                data = json.loads((REPO_ROOT / rel).read_text(encoding="utf-8"))
                events = _load_events(data["events"])
                auditor = StreamingAuditor(pack, clock=ManualClock())
                verdict = None
                for ev in events:
                    _, maybe_v = auditor.process_event(ev)
                    if maybe_v is not None:
                        verdict = maybe_v
                if verdict is None:
                    verdicts = auditor.flush_all()
                    assert len(verdicts) == 1
                    verdict = verdicts[0]
                got = verdict.rule_verdicts[rule.id]
                assert got == expected_status, (
                    f"{rel}: expected {rule.id}={expected_status}, got {got} "
                    f"(findings={verdict.findings})"
                )
                assert verdict.pack_hash == pack.pack.pack_hash
                assert auditor.active_call_count == 0


@pytest.mark.quick
def test_streaming_s0_emission_index_and_order_independence() -> None:
    pack = compile_pack(load_policy_pack(REPO_ROOT / DEFAULT_PACK_REL))
    raw_r010 = (REPO_ROOT / "tests/fixtures/rules/R-010_pos.json").read_text(encoding="utf-8")
    data = json.loads(raw_r010)
    events = _load_events(data["events"])

    auditor = StreamingAuditor(pack, clock=ManualClock())
    f0, v0 = auditor.process_event(events[0])
    assert f0 == () and v0 is None
    f1, v1 = auditor.process_event(events[1])
    assert v1 is None
    assert any(
        f.rule_id == "R-010" and f.severity == "S0" and f.emitted_at_event_index == 1 for f in f1
    )
    _, v2 = auditor.process_event(events[2])
    assert v2 is not None and v2.verdict == "VIOLATION"

    # Reordered arrival (call_ended arrives first, call_started arrives last) produces same verdict
    auditor_rev = StreamingAuditor(pack, clock=ManualClock())
    for ev in reversed(events):
        _, maybe_v = auditor_rev.process_event(ev)
    assert maybe_v is not None
    assert maybe_v.rule_verdicts == v2.rule_verdicts


@pytest.mark.quick
def test_dedupe_conflict_reorder_overflow_ttl_and_dead_letter() -> None:
    pack = compile_pack(load_policy_pack(REPO_ROOT / DEFAULT_PACK_REL))
    raw_r001 = (REPO_ROOT / "tests/fixtures/rules/R-001_neg.json").read_text(encoding="utf-8")
    data = json.loads(raw_r001)
    events = _load_events(data["events"])

    # Identical duplicate ignored
    aud = StreamingAuditor(pack, clock=ManualClock())
    aud.process_event(events[0])
    f_dup, v_dup = aud.process_event(events[0])
    assert f_dup == () and v_dup is None
    aud.process_event(events[1])
    _, v_end = aud.process_event(events[2])
    assert v_end is not None and v_end.rule_verdicts["R-050"] == "PASS"

    # Conflicting duplicate (same seq=1, different text) triggers R-050 and fail-closed obligations
    bad_ev = _load_events(
        [
            {
                "schema_version": 1,
                "call_id": events[1].call_id,
                "seq": 1,
                "ts": events[1].ts_raw,
                "type": "turn",
                "speaker": "agent",
                "text": "Tampered duplicate text.",
            }
        ]
    )[0]
    aud_c = StreamingAuditor(pack, clock=ManualClock())
    aud_c.process_event(events[0])
    aud_c.process_event(events[1])
    f_conf, _ = aud_c.process_event(bad_ev)
    assert any(f.rule_id == "R-050" and f.status == "VIOLATION" for f in f_conf)
    _, v_conf = aud_c.process_event(events[2])
    assert v_conf is not None and v_conf.degraded
    assert v_conf.rule_verdicts["R-002"] == "INDETERMINATE"

    # Reorder time expiry & TTL eviction
    clock = ManualClock()
    aud_ttl = StreamingAuditor(
        pack,
        clock=clock,
        config=EngineConfig(
            reorder=ReorderConfig(max_events=2, max_wait_seconds=5.0),
            inactivity_ttl_seconds=60.0,
        ),
    )
    aud_ttl.process_event(events[0])
    assert aud_ttl.active_call_count == 1
    clock.advance(61.0)
    evicted = aud_ttl.evict_expired()
    assert len(evicted) == 1
    assert auditor_active_zero(aud_ttl)
    assert evicted[0].rule_verdicts["R-050"] == "VIOLATION"
    assert evicted[0].rule_verdicts["R-002"] == "INDETERMINATE"

    # Dead letter touch marks R-050 VIOLATION and obligations INDETERMINATE
    aud_dl = StreamingAuditor(pack, clock=ManualClock())
    dl_findings = aud_dl.record_dead_letter("dl-call", "DEAD_LETTER_MALFORMED_JSON", "bad json")
    assert any(f.rule_id == "R-050" for f in dl_findings)
    dl_verdicts = aud_dl.flush_all()
    assert dl_verdicts[0].rule_verdicts["R-050"] == "VIOLATION"
    assert dl_verdicts[0].rule_verdicts["R-001"] == "INDETERMINATE"


def auditor_active_zero(aud: StreamingAuditor) -> bool:
    return aud.active_call_count == 0
