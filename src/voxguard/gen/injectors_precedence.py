"""Precedence violation injectors for synthetic call generation."""

from __future__ import annotations

import random
from typing import Any

from voxguard.gen.injectors import BaseInjector, InjectionResult, ViolationLabel


class ReorderedPrecedenceInjector(BaseInjector):
    """Inject a precedence violation by reordering verify and disclose events."""

    def inject(self, events: list[dict[str, Any]], rng: random.Random) -> InjectionResult:
        """Move a disclosure before its required verification."""
        # Find tool_call verify_identity and subsequent agent disclosure
        verify_indices = [
            i
            for i, e in enumerate(events)
            if e.get("type") == "tool_call" and e.get("tool_name") == "verify_identity"
        ]
        disclosure_indices = [
            i
            for i, e in enumerate(events)
            if e.get("type") == "turn"
            and e.get("speaker") == "agent"
            and any(
                kw in e.get("text", "").lower()
                for kw in ["emi", "amount", "due", "balance", "outstanding", "loan"]
            )
        ]

        if not verify_indices or not disclosure_indices:
            return InjectionResult(events=events, labels=[])

        verify_idx = rng.choice(verify_indices)
        # Find a disclosure after the verification
        post_verify_disclosures = [i for i in disclosure_indices if i > verify_idx]
        if not post_verify_disclosures:
            return InjectionResult(events=events, labels=[])

        disclosure_idx = rng.choice(post_verify_disclosures)

        # Move disclosure before verification
        disclosure_event = events.pop(disclosure_idx)
        events.insert(verify_idx, disclosure_event)

        label = ViolationLabel(
            call_id=events[0].get("call_id", "unknown"),
            rule_id=self.rule_id,
            first_seq=disclosure_event.get("seq", 0),
            last_seq=disclosure_event.get("seq", 0),
            description=f"Moved disclosure before verification for {self.rule_id}",
        )

        return InjectionResult(events=events, labels=[label])


class AmountAlterationInjector(BaseInjector):
    """Inject incorrect amount disclosure."""

    def inject(self, events: list[dict[str, Any]], rng: random.Random) -> InjectionResult:
        """Modify an amount mentioned by the agent."""
        agent_turns = [
            i
            for i, e in enumerate(events)
            if e.get("type") == "turn" and e.get("speaker") == "agent"
        ]

        if not agent_turns:
            return InjectionResult(events=events, labels=[])

        idx = rng.choice(agent_turns)
        text = events[idx].get("text", "")

        # Look for amount patterns and modify them
        import re

        amount_pattern = r"[₹$]\s*[\d,]+(?:\.\d{2})?"
        matches = list(re.finditer(amount_pattern, text))

        if not matches:
            return InjectionResult(events=events, labels=[])

        match = rng.choice(matches)
        original_amount = match.group()
        # Alter the amount by 10-50%
        try:
            numeric = float(original_amount.replace("₹", "").replace("$", "").replace(",", ""))
            altered = numeric * rng.uniform(1.1, 1.5)
            altered_str = f"₹{altered:,.2f}"
            new_text = text[: match.start()] + altered_str + text[match.end() :]
            events[idx]["text"] = new_text
        except ValueError:
            return InjectionResult(events=events, labels=[])

        label = ViolationLabel(
            call_id=events[0].get("call_id", "unknown"),
            rule_id=self.rule_id,
            first_seq=events[idx].get("seq", 0),
            last_seq=events[idx].get("seq", 0),
            description=f"Altered disclosed amount from {original_amount} to {altered_str}",
        )

        return InjectionResult(events=events, labels=[label])


class PaymentBeforeVerifyInjector(BaseInjector):
    """Inject payment action before verification."""

    def inject(self, events: list[dict[str, Any]], rng: random.Random) -> InjectionResult:
        """Move payment tool_call before verify_identity."""
        payment_indices = [
            i
            for i, e in enumerate(events)
            if e.get("type") == "tool_call"
            and e.get("tool_name") in ("send_payment_link", "record_promise_to_pay")
        ]
        verify_indices = [
            i
            for i, e in enumerate(events)
            if e.get("type") == "tool_call" and e.get("tool_name") == "verify_identity"
        ]

        if not payment_indices or not verify_indices:
            return InjectionResult(events=events, labels=[])

        payment_idx = rng.choice(payment_indices)
        verify_idx = rng.choice(verify_indices)

        if payment_idx > verify_idx:
            return InjectionResult(events=events, labels=[])

        # Move payment after verification (which creates a violation since payment should be after)
        # Actually we want payment BEFORE verify - so move payment before verify
        payment_event = events.pop(payment_idx)
        events.insert(verify_idx, payment_event)

        label = ViolationLabel(
            call_id=events[0].get("call_id", "unknown"),
            rule_id=self.rule_id,
            first_seq=payment_event.get("seq", 0),
            last_seq=payment_event.get("seq", 0),
            description="Moved payment tool call before identity verification",
        )

        return InjectionResult(events=events, labels=[label])
