"""Tests for scenario definitions and logic."""

from __future__ import annotations

import pytest

from voxguard.gen.scenarios import Scenario, get_scenario, list_scenarios


class TestScenarios:
    """Test scenario definitions and access."""

    def test_all_scenarios_defined(self) -> None:
        """All 8 scenarios should be defined."""
        scenarios = list_scenarios()
        expected = {
            "emi_reminder",
            "promise_to_pay",
            "dispute",
            "hardship",
            "wrong_person",
            "callback_request",
            "opt_out",
            "kyc",
        }
        assert set(scenarios) == expected

    def test_scenario_structure(self) -> None:
        """Each scenario should have required fields."""
        for name in list_scenarios():
            scenario = get_scenario(name)
            assert isinstance(scenario, Scenario)
            assert scenario.name == name
            assert isinstance(scenario.description, str)
            assert len(scenario.description) > 0
            assert isinstance(scenario.stages, list)
            assert len(scenario.stages) >= 4
            assert isinstance(scenario.typical_duration_seconds, tuple)
            assert len(scenario.typical_duration_seconds) == 2
            assert scenario.typical_duration_seconds[0] <= scenario.typical_duration_seconds[1]
            assert isinstance(scenario.typical_turns, tuple)
            assert len(scenario.typical_turns) == 2
            assert scenario.typical_turns[0] <= scenario.typical_turns[1]
            assert isinstance(scenario.customer_personas, list)
            assert len(scenario.customer_personas) >= 1
            assert 0.0 <= scenario.violation_probability <= 1.0

    def test_scenario_stages_are_valid(self) -> None:
        """Scenario stages should follow expected flow."""
        for name in list_scenarios():
            scenario = get_scenario(name)
            # All scenarios should have opening, verification, disclosure stages
            assert "opening" in scenario.stages
            assert "verification" in scenario.stages
            assert "disclosure" in scenario.stages
            assert "close" in scenario.stages

    def test_personas_exist(self) -> None:
        """All referenced personas should exist."""
        from voxguard.gen.personas import list_personas

        set(list_personas())
        for name in list_scenarios():
            scenario = get_scenario(name)
            for persona in scenario.customer_personas:
                assert persona in list_personas(), (
                    f"Scenario {name} references unknown persona: {persona}"
                )

    def test_violation_probabilities_are_reasonable(self) -> None:
        """Violation probabilities should be reasonable."""
        for name in list_scenarios():
            scenario = get_scenario(name)
            assert 0.0 <= scenario.violation_probability <= 0.5, (
                f"Scenario {name} has unreasonable violation_probability: "
                f"{scenario.violation_probability}"
            )


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
