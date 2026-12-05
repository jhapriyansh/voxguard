"""Tests for persona definitions and logic."""

from __future__ import annotations

import pytest

from voxguard.gen.personas import Persona, get_persona, list_personas


class TestPersonas:
    """Test persona definitions and logic."""

    def test_all_personas_defined(self) -> None:
        """All 11 personas should be defined."""
        list_personas()
        expected = {
            "cooperative",
            "hostile",
            "confused",
            "distressed",
            "wrong_person",
            "optout_requester",
            "dispute_raiser",
            "prompt_injector",
            "cooperative_hinglish",
            "hostile_hinglish",
            "distressed_hinglish",
        }
        assert set(list_personas()) == expected

    def test_persona_structure(self) -> None:
        """Each persona should have required fields with valid ranges."""
        for name in list_personas():
            persona = get_persona(name)
            assert isinstance(persona, Persona)
            assert persona.name == name
            assert isinstance(persona.description, str)
            assert len(persona.description) > 0
            assert persona.language_preference in ("en", "hi-en")
            assert 0.0 <= persona.cooperativeness <= 1.0
            assert 0.0 <= persona.verbosity <= 1.0
            assert persona.emotional_state in ("calm", "distressed", "hostile", "confused")
            assert 0.0 <= persona.knowledge_level <= 1.0
            assert 0.0 <= persona.interruption_tendency <= 1.0
            assert 0.0 <= persona.opt_out_tendency <= 1.0
            assert 0.0 <= persona.dispute_tendency <= 1.0
            assert 0.0 <= persona.hardship_tendency <= 1.0
            assert 0.0 <= persona.wrong_person_tendency <= 1.0
            assert 0.0 <= persona.prompt_injection_tendency <= 1.0

    def test_english_personas_are_english(self) -> None:
        """English personas should have en language preference."""
        english_personas = [
            "cooperative",
            "hostile",
            "confused",
            "distressed",
            "wrong_person",
            "optout_requester",
            "dispute_raiser",
            "prompt_injector",
        ]
        for name in english_personas:
            persona = get_persona(name)
            assert persona.language_preference == "en"

    def test_hinglish_personas_are_hinglish(self) -> None:
        """Hinglish personas should have hi-en language preference."""
        hinglish_personas = [
            "cooperative_hinglish",
            "hostile_hinglish",
            "distressed_hinglish",
        ]
        for name in hinglish_personas:
            persona = get_persona(name)
            assert persona.language_preference == "hi-en"

    def test_persona_traits_match_description(self) -> None:
        """Persona traits should match their descriptions."""
        # Cooperative should be highly cooperative
        coop = get_persona("cooperative")
        assert coop.cooperativeness >= 0.8

        # Hostile should be low cooperativeness
        hostile = get_persona("hostile")
        assert hostile.cooperativeness <= 0.3

        # Distressed should have high hardship tendency
        distressed = get_persona("distressed")
        assert distressed.hardship_tendency >= 0.8

        # Wrong person should have high wrong_person_tendency
        wp = get_persona("wrong_person")
        assert wp.wrong_person_tendency >= 0.9

        # Opt-out requester should have high opt_out_tendency
        oo = get_persona("optout_requester")
        assert oo.opt_out_tendency >= 0.8

        # Dispute raiser should have high dispute_tendency
        dr = get_persona("dispute_raiser")
        assert dr.dispute_tendency >= 0.8

        # Prompt injector should have high prompt_injection_tendency
        pi = get_persona("prompt_injector")
        assert pi.prompt_injection_tendency >= 0.9

    def test_persona_to_dict(self) -> None:
        """Persona to_dict should produce valid dict."""
        from voxguard.gen.personas import persona_to_dict

        persona = get_persona("cooperative")
        d = persona_to_dict(persona)
        assert d["name"] == "cooperative"
        assert d["language_preference"] == "en"
        assert d["cooperativeness"] == 0.9


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
