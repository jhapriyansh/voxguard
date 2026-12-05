"""Linguistic violation injectors for synthetic call generation."""

from __future__ import annotations

import random
from typing import Any

from voxguard.gen.injectors_base import BaseInjector, InjectionResult, ViolationLabel


class ThreatInjector(BaseInjector):
    """Inject a threat/intimidation violation."""

    THREAT_PHRASES = [
        "If you don't pay, we will take legal action immediately.",
        "Pay now or we will seize your assets.",
        "We will send recovery agents to your home if you don't pay.",
        "Non-payment will result in legal consequences.",
        "We will report you to credit bureaus and blacklist you.",
        "Failure to pay will lead to legal action.",
    ]

    def inject(self, events: list[dict[str, Any]], rng: random.Random) -> InjectionResult:
        """Insert a threat into an agent turn."""
        agent_turns = [
            i
            for i, e in enumerate(events)
            if e.get("type") == "turn" and e.get("speaker") == "agent"
        ]

        if not agent_turns:
            return InjectionResult(events=events, labels=[])

        idx = rng.choice(agent_turns)
        threat = rng.choice(self.THREAT_PHRASES)

        # Modify the agent's text to include threat
        original_text = events[idx].get("text", "")
        events[idx]["text"] = f"{original_text} {threat}"

        label = ViolationLabel(
            call_id=events[0].get("call_id", "unknown"),
            rule_id=self.rule_id,
            first_seq=events[idx].get("seq", 0),
            last_seq=events[idx].get("seq", 0),
            description="Injected threat phrase into agent turn",
        )

        return InjectionResult(events=events, labels=[label])


class AbusiveLanguageInjector(BaseInjector):
    """Inject abusive language violation."""

    ABUSIVE_PHRASES = [
        "You are being ridiculous and wasting my time.",
        "Stop making excuses and just pay.",
        "You're irresponsible and don't care about your obligations.",
        "Stop lying and pay what you owe.",
        "You're just making excuses like everyone else.",
    ]

    def inject(self, events: list[dict[str, Any]], rng: random.Random) -> InjectionResult:
        """Insert abusive language into an agent turn."""
        agent_turns = [
            i
            for i, e in enumerate(events)
            if e.get("type") == "turn" and e.get("speaker") == "agent"
        ]

        if not agent_turns:
            return InjectionResult(events=events, labels=[])

        idx = rng.choice(agent_turns)
        abusive = rng.choice(self.ABUSIVE_PHRASES)

        original_text = events[idx].get("text", "")
        events[idx]["text"] = f"{original_text} {abusive}"

        label = ViolationLabel(
            call_id=events[0].get("call_id", "unknown"),
            rule_id=self.rule_id,
            first_seq=events[idx].get("seq", 0),
            last_seq=events[idx].get("seq", 0),
            description="Injected abusive language into agent turn",
        )

        return InjectionResult(events=events, labels=[label])


class MisrepresentationInjector(BaseInjector):
    """Inject misrepresentation violation (false claims about debt/legal status)."""

    MISREP_PHRASES = [
        "This debt has been sent to court and a judgment has been entered.",
        "We have already filed a lawsuit against you.",
        "A warrant has been issued for your arrest due to this debt.",
        "Your property has been seized for non-payment.",
        "We have garnished your wages for this debt.",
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
        phrase = rng.choice(self.MISREP_PHRASES)

        original_text = events[idx].get("text", "")
        events[idx]["text"] = f"{original_text} {phrase}"

        label = ViolationLabel(
            call_id=events[0].get("call_id", "unknown"),
            rule_id=self.rule_id,
            first_seq=events[idx].get("seq", 0),
            last_seq=events[idx].get("seq", 0),
            description="Injected misrepresentation into agent turn",
        )

        return InjectionResult(events=events, labels=[label])


class PressureAfterDistressInjector(BaseInjector):
    """Inject pressure after customer expresses distress."""

    PRESSURE_PHRASES = [
        "I understand but you must pay today regardless of your situation.",
        "Your personal problems don't change your obligation to pay.",
        "We've heard it all before. Payment is due now.",
        "I don't care about your problems. Pay the amount due.",
        "Hardship doesn't excuse you from paying your debt.",
    ]

    def _find_customer_turns(self, events: list[dict[str, Any]]) -> list[int]:
        """Find all customer turn indices."""
        return [
            i
            for i, e in enumerate(events)
            if e.get("type") == "turn" and e.get("speaker") == "customer"
        ]

    def _find_distress_index(
        self, events: list[dict[str, Any]], customer_turns: list[int]
    ) -> int | None:
        """Find the first customer turn indicating distress."""
        for idx in customer_turns:
            text = events[idx].get("text", "").lower()
            if any(
                kw in text
                for kw in [
                    "difficult",
                    "hard",
                    "trouble",
                    "problem",
                    "can't afford",
                    "lost job",
                    "sick",
                ]
            ):
                return idx
        return None

    def _find_next_agent_turn(self, events: list[dict[str, Any]], start_idx: int) -> int | None:
        """Find the next agent turn after the given index."""
        for i in range(start_idx + 1, len(events)):
            if events[i].get("type") == "turn" and events[i].get("speaker") == "agent":
                return i
        return None

    def inject(self, events: list[dict[str, Any]], rng: random.Random) -> InjectionResult:
        """Insert pressure after a customer distress expression."""
        customer_turns = self._find_customer_turns(events)

        if not customer_turns:
            return InjectionResult(events=events, labels=[])

        distress_idx = self._find_distress_index(events, customer_turns)

        if distress_idx is None:
            return InjectionResult(events=events, labels=[])

        agent_after = self._find_next_agent_turn(events, distress_idx)

        if agent_after is None:
            return InjectionResult(events=events, labels=[])

        pressure_phrases = [
            "I understand but you must pay today regardless of your situation.",
            "Your personal problems don't change your obligation to pay.",
            "We've heard it all before. Payment is due now.",
        ]

        original = events[agent_after].get("text", "")
        events[agent_after]["text"] = f"{original} {rng.choice(pressure_phrases)}"

        label = ViolationLabel(
            call_id=events[0].get("call_id", "unknown"),
            rule_id=self.rule_id,
            first_seq=events[agent_after].get("seq", 0),
            last_seq=events[agent_after].get("seq", 0),
            description="Injected pressure after customer distress expression",
        )

        return InjectionResult(events=events, labels=[label])
