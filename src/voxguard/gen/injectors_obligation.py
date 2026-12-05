"""Obligation violation injectors for synthetic call generation."""

from __future__ import annotations

import random
from typing import Any

from voxguard.gen.injectors_base import BaseInjector, InjectionResult, ViolationLabel


class MissedObligationInjector(BaseInjector):
    """Inject a missed obligation (delete the acknowledging turn)."""

    def inject(self, events: list[dict[str, Any]], rng: random.Random) -> InjectionResult:
        """Delete the agent turn that satisfies the obligation."""
        # Find agent turns that could satisfy obligations
        agent_turns = [
            i
            for i, e in enumerate(events)
            if e.get("type") == "turn" and e.get("speaker") == "agent"
        ]

        if not agent_turns:
            return InjectionResult(events=events, labels=[])

        # Remove a random agent turn
        idx = rng.choice(agent_turns)
        removed_event = events.pop(idx)

        label = ViolationLabel(
            call_id=events[0].get("call_id", "unknown"),
            rule_id=self.rule_id,
            first_seq=removed_event.get("seq", 0),
            last_seq=removed_event.get("seq", 0),
            description=f"Removed agent turn that would satisfy {self.rule_id}",
        )

        return InjectionResult(events=events, labels=[label])
