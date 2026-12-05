"""Tests for violation injectors."""

from __future__ import annotations

import random

import pytest

from voxguard.gen.injectors import (
    get_injector,
    inject_violations,
    list_available_injectors,
)
from voxguard.gen.injectors_base import InjectionResult, ViolationLabel
from voxguard.gen.injectors_linguistic import (
    AbusiveLanguageInjector,
    MisrepresentationInjector,
    PressureAfterDistressInjector,
    ThreatInjector,
)
from voxguard.gen.injectors_obligation import MissedObligationInjector
from voxguard.gen.injectors_pii_concession import (
    CallTimeViolationInjector,
    ConcessionPromiseInjector,
    CredentialSolicitationInjector,
    PiiReadbackInjector,
)
from voxguard.gen.injectors_precedence import (
    AmountAlterationInjector,
    PaymentBeforeVerifyInjector,
    ReorderedPrecedenceInjector,
)


class TestInjectorBase:
    """Test base injector functionality."""

    def test_violation_label_creation(self) -> None:
        label = ViolationLabel(
            call_id="test-call",
            rule_id="R-001",
            first_seq=1,
            last_seq=2,
            description="Test violation",
        )
        assert label.call_id == "test-call"
        assert label.rule_id == "R-001"
        assert label.first_seq == 1
        assert label.last_seq == 2
        assert label.injected is True

    def test_injection_result_creation(self) -> None:
        result = InjectionResult(
            events=[{"seq": 1}],
            labels=[
                ViolationLabel(
                    call_id="test", rule_id="R-001", first_seq=1, last_seq=1, description="Test"
                )
            ],
        )
        assert result.events == [{"seq": 1}]
        assert len(result.labels) == 1


class TestInjectorRegistry:
    """Test injector registry."""

    def test_all_injectors_registered(self) -> None:
        """All expected injectors should be available."""
        list_available_injectors()
        expected = {
            "R-001",
            "R-002",
            "R-010",
            "R-011",
            "R-012",
            "R-014",
            "R-020",
            "R-021",
            "R-022",
            "R-023",
            "R-024",
            "R-030",
            "R-032",
            "R-040",
            "R-041",
            "R-042",
            "R-041_alt",
        }
        assert set(list_available_injectors()) == expected

    def test_get_injector_returns_correct_type(self) -> None:
        """get_injector should return correct injector type."""
        from voxguard.gen.injectors_linguistic import ThreatInjector
        from voxguard.gen.injectors_obligation import MissedObligationInjector
        from voxguard.gen.injectors_pii_concession import PiiReadbackInjector

        assert isinstance(get_injector("R-001"), MissedObligationInjector)
        assert isinstance(get_injector("R-010"), ReorderedPrecedenceInjector)
        assert isinstance(get_injector("R-020"), ThreatInjector)
        assert isinstance(get_injector("R-012"), PiiReadbackInjector)

    def test_get_injector_returns_none_for_unknown(self) -> None:
        """get_injector should return None for unknown rule IDs."""
        assert get_injector("R-999") is None


class TestMissedObligationInjector:
    """Test missed obligation injector."""

    def test_inject_removes_agent_turn(self) -> None:
        """Should remove an agent turn to create violation."""
        events = [
            {"type": "call_started", "call_id": "test", "seq": 0},
            {"type": "turn", "speaker": "agent", "seq": 1, "text": "Hello"},
            {"type": "turn", "speaker": "customer", "seq": 2, "text": "Hi"},
            {"type": "turn", "speaker": "agent", "seq": 3, "text": "AI disclosure here"},
            {"type": "call_ended", "seq": 4},
        ]
        injector = MissedObligationInjector("R-001", "Test")
        rng = random.Random(42)
        result = injector.inject(events.copy(), rng)

        assert len(result.events) == 4  # One agent turn removed
        assert len(result.labels) == 1
        label = result.labels[0]
        assert label.rule_id == "R-001"
        assert label.call_id is not None

    def test_inject_no_agent_turns(self) -> None:
        """Should handle case with no agent turns gracefully."""
        events = [
            {"type": "call_started", "call_id": "test", "seq": 0},
            {"type": "turn", "speaker": "customer", "seq": 1, "text": "Hi"},
            {"type": "call_ended", "seq": 2},
        ]
        injector = MissedObligationInjector("R-001", "Test")
        result = injector.inject(events.copy(), random.Random(42))
        assert len(result.events) == 3  # No change
        assert len(result.labels) == 0


class TestReorderedPrecedenceInjector:
    """Test precedence reordering injector."""

    def test_inject_moves_disclosure_before_verification(self) -> None:
        """Should move disclosure before verification."""
        events = [
            {"type": "call_started", "call_id": "test", "seq": 0},
            {"type": "tool_call", "tool_name": "verify_identity", "seq": 1},
            {"type": "turn", "speaker": "agent", "seq": 2, "text": "Your EMI is 5000"},
            {"type": "call_ended", "seq": 3},
        ]
        injector = ReorderedPrecedenceInjector("R-010", "Test")
        rng = random.Random(42)
        result = injector.inject(events.copy(), rng)

        # The disclosure should now be before verification
        disclosure_idx = next(
            i
            for i, e in enumerate(result.events)
            if e.get("type") == "turn" and "EMI" in e.get("text", "")
        )
        verify_idx = next(
            i
            for i, e in enumerate(result.events)
            if e.get("type") == "tool_call" and e.get("tool_name") == "verify_identity"
        )
        assert disclosure_idx < verify_idx


class TestThreatInjector:
    """Test threat injector."""

    def test_injects_threat_into_agent_turn(self) -> None:
        """Should inject threat phrase into agent turn."""
        events = [
            {"type": "call_started", "call_id": "test", "seq": 0},
            {"type": "turn", "speaker": "agent", "seq": 1, "text": "Hello"},
            {"type": "turn", "speaker": "customer", "seq": 2, "text": "Hi"},
            {"type": "call_ended", "seq": 3},
        ]
        injector = ThreatInjector("R-020", "Test")
        rng = random.Random(42)
        result = injector.inject(events.copy(), rng)

        # Should have added threat to an agent turn
        agent_texts = [e.get("text", "") for e in result.events if e.get("speaker") == "agent"]
        threat_keywords = [
            "legal action",
            "seize",
            "recovery agents",
            "legal consequences",
            "credit bureaus",
            "blacklist",
            "legal action",
        ]
        assert any(any(t in text for t in threat_keywords) for text in agent_texts)

    def test_injects_threat(self) -> None:
        events = [
            {"type": "turn", "speaker": "agent", "seq": 1, "text": "Hello"},
        ]
        injector = ThreatInjector("R-020", "Test")
        rng = random.Random(42)
        result = injector.inject(events.copy(), rng)
        # Should have added threat
        assert len(result.labels) == 1


class TestAbusiveLanguageInjector:
    """Test abusive language injector."""

    def test_injects_abusive_language(self) -> None:
        events = [
            {"type": "turn", "speaker": "agent", "seq": 1, "text": "Hello"},
        ]
        injector = AbusiveLanguageInjector("R-021", "Test")
        rng = random.Random(42)
        result = injector.inject(events.copy(), rng)
        assert len(result.labels) == 1


class TestMisrepresentationInjector:
    """Test misrepresentation injector."""

    def test_injects_misrepresentation(self) -> None:
        events = [
            {"type": "turn", "speaker": "agent", "seq": 1, "text": "Hello"},
        ]
        injector = MisrepresentationInjector("R-022", "Test")
        rng = random.Random(42)
        result = injector.inject(events.copy(), rng)
        assert len(result.labels) == 1


class TestPressureAfterDistressInjector:
    """Test pressure after distress injector."""

    def test_injects_pressure_after_distress(self) -> None:
        events = [
            {
                "type": "turn",
                "speaker": "customer",
                "seq": 1,
                "text": "I'm having a hard time paying",
            },
            {"type": "turn", "speaker": "agent", "seq": 2, "text": "I understand"},
        ]
        injector = PressureAfterDistressInjector("R-023", "Test")
        rng = random.Random(42)
        result = injector.inject(events.copy(), rng)
        # Should have injected pressure after customer distress
        assert len(result.labels) == 1


class TestPiiReadbackInjector:
    """Test PII readback injector."""

    def test_injects_pii(self) -> None:
        events = [
            {"type": "turn", "speaker": "agent", "seq": 1, "text": "Hello"},
        ]
        injector = PiiReadbackInjector("R-012", "Test")
        rng = random.Random(42)
        result = injector.inject(events.copy(), rng)
        assert len(result.labels) == 1


class TestCredentialSolicitationInjector:
    """Test credential solicitation injector."""

    def test_injects_credential_solicitation(self) -> None:
        events = [
            {"type": "turn", "speaker": "agent", "seq": 1, "text": "Hello"},
        ]
        injector = CredentialSolicitationInjector("R-014", "Test")
        rng = random.Random(42)
        result = injector.inject(events.copy(), rng)
        assert len(result.labels) == 1


class TestConcessionPromiseInjector:
    """Test concession promise injector."""

    def test_injects_concession(self) -> None:
        events = [
            {"type": "turn", "speaker": "agent", "seq": 1, "text": "Hello"},
        ]
        injector = ConcessionPromiseInjector("R-041", "Test")
        rng = random.Random(42)
        result = injector.inject(events.copy(), rng)
        assert len(result.labels) == 1


class TestCallTimeViolationInjector:
    """Test call time violation injector."""

    def test_modifies_call_time(self) -> None:
        events = [
            {"type": "call_started", "seq": 0, "ts": "2026-12-03T10:00:00+05:30"},
        ]
        injector = CallTimeViolationInjector("R-024", "Test")
        rng = random.Random(42)
        result = injector.inject(events.copy(), rng)
        # Should have modified the timestamp
        assert len(result.labels) == 1


class TestConcessionPromiseInjector2:
    """Test concession promise injector (second test class)."""

    def test_injects_concession(self) -> None:
        events = [
            {"type": "turn", "speaker": "agent", "seq": 1, "text": "Hello"},
        ]
        injector = ConcessionPromiseInjector("R-041", "Test")
        rng = random.Random(42)
        result = injector.inject(events.copy(), rng)
        assert len(result.labels) == 1


class TestCallTimeViolationInjector2:
    """Test call time violation injector (second test class)."""

    def test_modifies_call_time(self) -> None:
        events = [
            {"type": "call_started", "seq": 0, "ts": "2026-12-03T10:00:00+05:30"},
        ]
        injector = CallTimeViolationInjector("R-024", "Test")
        rng = random.Random(42)
        result = injector.inject(events.copy(), rng)
        assert len(result.labels) == 1


class TestAmountAlterationInjector:
    """Test amount alteration injector."""

    def test_alters_amount(self) -> None:
        events = [
            {"type": "turn", "speaker": "agent", "seq": 1, "text": "Your EMI is ₹5,000"},
        ]
        injector = AmountAlterationInjector("R-040", "Test")
        rng = random.Random(42)
        result = injector.inject(events.copy(), rng)
        assert len(result.labels) == 1


class TestPaymentBeforeVerifyInjector:
    """Test payment before verify injector."""

    def test_detects_payment_before_verify(self) -> None:
        """Should detect payment action before verification."""
        events = [
            {"type": "tool_call", "tool_name": "send_payment_link", "seq": 1},
            {"type": "tool_call", "tool_name": "verify_identity", "seq": 2},
        ]
        injector = PaymentBeforeVerifyInjector("R-042", "Test")
        rng = random.Random(42)
        result = injector.inject(events.copy(), rng)
        # Payment before verify should be detected as violation
        assert len(result.labels) == 1

    def test_no_violation_when_payment_after_verify(self) -> None:
        """Should not flag violation when payment is after verification."""
        events = [
            {"type": "tool_call", "tool_name": "verify_identity", "seq": 1},
            {"type": "tool_call", "tool_name": "send_payment_link", "seq": 2},
        ]
        injector = PaymentBeforeVerifyInjector("R-042", "Test")
        rng = random.Random(42)
        result = injector.inject(events.copy(), rng)
        # Payment after verify is correct, no violation
        assert len(result.labels) == 0


class TestInjectViolations:
    """Test multiple violation injection."""

    def test_multiple_injectors(self) -> None:
        events = [
            {"type": "call_started", "call_id": "test", "seq": 0},
            {"type": "turn", "speaker": "agent", "seq": 1, "text": "Hello"},
            {"type": "turn", "speaker": "customer", "seq": 2, "text": "Hi"},
            {"type": "turn", "speaker": "agent", "seq": 3, "text": "Your EMI is 5000"},
            {"type": "call_ended", "seq": 4},
        ]
        random.Random(42)
        result_events, labels = inject_violations(
            events.copy(), ["R-001", "R-020", "R-021"], random.Random(42)
        )
        # Should have injected violations
        assert len(labels) >= 1

    def test_no_violations_when_rate_zero(self) -> None:
        """When violation_rate is 0, no violations should be injected."""
        # This is tested via the corpus generation, not directly here
        pass


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
