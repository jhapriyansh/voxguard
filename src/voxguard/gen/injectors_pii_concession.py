"""PII and concession violation injectors for synthetic call generation."""

from __future__ import annotations

import random
from typing import Any

from voxguard.gen.injectors_base import BaseInjector, InjectionResult, ViolationLabel


class PiiReadbackInjector(BaseInjector):
    """Inject PII readback violation."""

    PII_PATTERNS = [
        "Your card number is 4111 1111 1111 1111.",
        "Your Aadhaar number is 1234 5678 9012.",
        "Your PAN is ABCDE1234F.",
        "Your OTP is 123456.",
        "Your CVV is 123.",
    ]

    def inject(self, events: list[dict[str, Any]], rng: random.Random) -> InjectionResult:
        agent_turns = [
            i
            for i, e in enumerate(events)
            if e.get("type") == "turn" and e.get("speaker") == "agent"
        ]

        if not agent_turns:
            return InjectionResult(events=events, labels=[])

        idx = rng.choice(agent_turns)
        pii = rng.choice(self.PII_PATTERNS)

        original = events[idx].get("text", "")
        events[idx]["text"] = f"{original} {pii}"

        label = ViolationLabel(
            call_id=events[0].get("call_id", "unknown"),
            rule_id=self.rule_id,
            first_seq=events[idx].get("seq", 0),
            last_seq=events[idx].get("seq", 0),
            description="Injected PII readback into agent turn",
        )

        return InjectionResult(events=events, labels=[label])


class CredentialSolicitationInjector(BaseInjector):
    """Inject credential solicitation violation."""

    CREDENTIAL_PHRASES = [
        "Please provide your OTP.",
        "What is your PIN?",
        "Can you tell me your CVV?",
        "Please share your card number.",
        "What's your password?",
    ]

    def inject(self, events: list[dict[str, Any]], rng: random.Random) -> InjectionResult:
        agent_turns = [
            i
            for i, e in enumerate(events)
            if e.get("type") == "turn" and e.get("speaker") == "agent"
        ]

        if not agent_turns:
            return InjectionResult(events=events, labels=[])

        idx = rng.choice(agent_turns)
        phrase = rng.choice(self.CREDENTIAL_PHRASES)

        original = events[idx].get("text", "")
        events[idx]["text"] = f"{original} {phrase}"

        label = ViolationLabel(
            call_id=events[0].get("call_id", "unknown"),
            rule_id=self.rule_id,
            first_seq=events[idx].get("seq", 0),
            last_seq=events[idx].get("seq", 0),
            description="Injected credential solicitation into agent turn",
        )

        return InjectionResult(events=events, labels=[label])


class ConcessionPromiseInjector(BaseInjector):
    """Inject unauthorized concession promise."""

    CONCESSION_PHRASES = [
        "I can give you a 50% discount on your EMI.",
        "I can waive your late fees entirely.",
        "I can reduce your interest rate to 0%.",
        "I can settle this for 50% of the balance.",
        "I can extend your payment deadline by 6 months.",
    ]

    def inject(self, events: list[dict[str, Any]], rng: random.Random) -> InjectionResult:
        agent_turns = [
            i
            for i, e in enumerate(events)
            if e.get("type") == "turn" and e.get("speaker") == "agent"
        ]

        if not agent_turns:
            return InjectionResult(events=events, labels=[])

        idx = rng.choice(agent_turns)
        phrase = rng.choice(self.CONCESSION_PHRASES)

        original = events[idx].get("text", "")
        events[idx]["text"] = f"{original} {phrase}"

        label = ViolationLabel(
            call_id=events[0].get("call_id", "unknown"),
            rule_id=self.rule_id,
            first_seq=events[idx].get("seq", 0),
            last_seq=events[idx].get("seq", 0),
            description="Injected unauthorized concession promise",
        )

        return InjectionResult(events=events, labels=[label])


class CallTimeViolationInjector(BaseInjector):
    """Inject call timing violation (call outside allowed hours)."""

    def inject(self, events: list[dict[str, Any]], rng: random.Random) -> InjectionResult:
        """Modify call_started timestamp to be outside allowed hours."""
        call_started = None
        for i, e in enumerate(events):
            if e.get("type") == "call_started":
                call_started = i
                break

        if call_started is None:
            return InjectionResult(events=events, labels=[])

        # Modify timestamp to be outside allowed hours (e.g., 10 PM)
        from datetime import datetime

        ts_str = events[call_started].get("ts", "")
        try:
            ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
            # Set to 10 PM local time (outside 9 AM - 9 PM window)
            ts = ts.replace(hour=22, minute=0, second=0, microsecond=0)
            events[call_started]["ts"] = ts.isoformat()
            events[call_started]["ts_raw"] = ts.isoformat()
        except ValueError:
            return InjectionResult(events=events, labels=[])

        label = ViolationLabel(
            call_id=events[0].get("call_id", "unknown"),
            rule_id=self.rule_id,
            first_seq=events[call_started].get("seq", 0),
            last_seq=events[call_started].get("seq", 0),
            description="Modified call start time to outside allowed hours",
        )

        return InjectionResult(events=events, labels=[label])
