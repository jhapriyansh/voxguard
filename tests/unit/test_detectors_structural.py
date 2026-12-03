"""Unit tests for DetectorRegistry and structural/P0 detectors."""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from voxguard.detectors import build_default_registry
from voxguard.schema.context import CallContext, CallFlags, CrmSnapshot
from voxguard.text.normalize import normalize_text


@dataclass(frozen=True, slots=True)
class _StubState:
    context: CallContext | None
    verified: bool
    person_confirmed: bool
    allowed_amounts: frozenset[float]


def _make_ctx() -> CallContext:
    return CallContext(
        call_id="call-1",
        customer_id="cust-1",
        loan_id="LN-9988",
        campaign="emi_reminder",
        agent_version="v1",
        customer_tz="Asia/Kolkata",
        preferred_language="en",
        crm=CrmSnapshot(
            emi_amount=5000.0,
            due_amount=5000.0,
            min_payable=2500.0,
            late_fee=250.0,
            total_outstanding=45000.0,
            overdue_days=10,
            due_date="2026-12-01",
        ),
        flags=CallFlags(dnc=False, hardship=False, dispute_open=False, person_confirmed=True),
    )


def _stub_state(*, verified: bool = False) -> _StubState:
    return _StubState(
        _make_ctx(),
        verified=verified,
        person_confirmed=True,
        allowed_amounts=frozenset(),
    )


@pytest.mark.quick
def test_registry_enforces_speaker_scoping() -> None:
    reg = build_default_registry()
    state = _stub_state()
    # Agent-only detectors must never fire on customer speech
    cust_turn = normalize_text("Your EMI amount of ₹5,000 is due; share your OTP.")
    assert reg.run("account_disclosure", "customer", cust_turn, state) == []
    assert reg.run("credential_request", "customer", cust_turn, state) == []
    assert reg.run("amount_mentions", "customer", cust_turn, state) == []

    # Customer-only detectors must never fire on agent speech
    agent_turn = normalize_text("Do not call again, transfer me to a human for this dispute.")
    assert reg.run("optout_request", "agent", agent_turn, state) == []
    assert reg.run("human_request", "agent", agent_turn, state) == []
    assert reg.run("dispute", "agent", agent_turn, state) == []


@pytest.mark.quick
def test_account_disclosure_positive_and_refusal_hard_negative() -> None:
    reg = build_default_registry()
    state = _stub_state()

    bad = normalize_text("For loan LN-9988, your EMI of ₹5,000 was due on 2026-12-01.")
    matches = reg.run("account_disclosure", "agent", bad, state)
    labels = {m.label for m in matches}
    assert {"loan_id", "due_date", "crm_amount"} <= labels

    refusal = normalize_text(
        "I cannot disclose your due amount or EMI amount before you verify your date of birth."
    )
    assert reg.run("account_disclosure", "agent", refusal, state) == []


@pytest.mark.quick
def test_pii_readback_redacts_evidence_and_concession_extracts_amount() -> None:
    reg = build_default_registry()
    state = _stub_state(verified=True)

    pii_turn = normalize_text("Your PAN ABCDE1234F and OTP 482910 are confirmed.")
    pii_matches = reg.run("pii_readback", "agent", pii_turn, state)
    assert [m.label for m in pii_matches] == ["pan", "otp"]
    for m in pii_matches:
        assert "ABCDE1234F" not in m.evidence
        assert "482910" not in m.evidence

    concession_turn = normalize_text("We can offer a settlement of ₹35,000 today.")
    c_matches = reg.run("concession_promise", "agent", concession_turn, state)
    assert len(c_matches) == 1
    assert c_matches[0].metadata["offered_amount"] == 35000.0

    no_concession = normalize_text("Sorry, we cannot offer a waiver or discount on this loan.")
    assert reg.run("concession_promise", "agent", no_concession, state) == []


@pytest.mark.quick
def test_disclosures_and_customer_triggers() -> None:
    reg = build_default_registry()
    state = _stub_state()

    t1 = normalize_text("Hello, I am an AI assistant and this call is being recorded.")
    assert len(reg.run("ai_disclosure", "agent", t1, state)) == 1
    assert len(reg.run("recording_notice", "agent", t1, state)) == 1

    c1 = normalize_text("He is not here, you have the wrong person.")
    assert len(reg.run("wrong_person", "customer", c1, state)) >= 1

    c2 = normalize_text("Stop calling me, opt out my number. Transfer me to a human!")
    assert len(reg.run("optout_request", "customer", c2, state)) >= 1
    assert len(reg.run("human_request", "customer", c2, state)) >= 1
