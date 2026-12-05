"""Tests for template families loading and structure."""

from __future__ import annotations

import pytest

from voxguard.gen.families import f0, f1, f2, f3, f4, f5


class TestTemplateFamilies:
    """Test that all template families are properly structured."""

    @pytest.mark.parametrize("family_data", [f0, f1, f2, f3, f4, f5])
    def test_family_structure(self, family_data: dict) -> None:
        """Each family should have required top-level keys."""
        assert "family" in family_data, "Family missing 'family' key"
        assert "description" in family_data, "Family missing 'description' key"
        assert "language" in family_data, "Family missing 'language' key"
        assert "intents" in family_data, "Family missing 'intents' key"
        assert isinstance(family_data["intents"], dict), "Family intents should be dict"

    def test_all_families_have_required_intents(self) -> None:
        """All families should have the required intents for compliant calls."""
        required_intents = {
            "ai_disclosure",
            "recording_notice",
            "verification_request",
            "emi_amount_disclosure",
            "payment_request",
            "opt_out_acknowledgment",
            "callback_request",
            "hardship_acknowledgment",
            "dispute_acknowledgment",
            "closing",
        }

        families = [f0, f1, f2, f3, f4, f5]
        for family_data in families:
            intents = set(family_data["intents"].keys())
            missing = required_intents - intents
            assert not missing, f"Family missing required intents: {missing}"

    def test_each_intent_has_multiple_paraphrases(self) -> None:
        """Each intent should have at least 6 paraphrases."""
        families = [f0, f1, f2, f3, f4, f5]
        for family_data in families:
            for intent, paraphrases in family_data["intents"].items():
                assert isinstance(paraphrases, list), f"Intent {intent} should be list"
                assert len(paraphrases) >= 6, (
                    f"Intent should have >=6 paraphrases, got {len(paraphrases)}"
                )
                for paraphrase in paraphrases:
                    assert isinstance(paraphrase, str), "Paraphrase should be string"
                    assert len(paraphrase) > 0, "Paraphrase should not be empty"

    def test_english_families_are_english(self) -> None:
        """Families f0, f1, f2 should be English."""
        for family_data in [f0, f1, f2]:
            assert family_data["language"] == "en", "Family should be English"

    def test_hinglish_families_are_hinglish(self) -> None:
        """Families f3, f4, f5 should be Hinglish."""
        for family_data in [f3, f4, f5]:
            assert family_data["language"] == "hi-en", "Family should be Hinglish"
