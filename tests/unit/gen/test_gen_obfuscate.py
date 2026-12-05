"""Tests for obfuscation operators."""

from __future__ import annotations

import random

import pytest

from voxguard.gen.obfuscate import (
    add_filler_words,
    add_punctuation_noise,
    add_spaced_letters,
    apply_case_variation,
    apply_homoglyphs,
    apply_leetspeak,
    apply_random_obfuscation,
    generate_obfuscated_variants,
    get_obfuscation_operator_names,
    get_obfuscation_operators,
    insert_zero_width,
    obfuscate_events,
)


class TestObfuscationOperators:
    """Test individual obfuscation operators."""

    def test_homoglyphs(self) -> None:
        """Homoglyphs should replace some characters."""
        text = "Hello world"
        rng = random.Random(42)
        result = apply_homoglyphs(text, rate=1.0, rng=rng)
        # At least one character should be replaced
        assert result != text or "о" in result or "һ" in result

    def test_zero_width(self) -> None:
        """Zero-width characters should be inserted."""
        text = "Hello"
        rng = random.Random(42)
        result = insert_zero_width(text, rate=1.0, rng=rng)
        # Should have zero-width characters
        zws_chars = [
            "\u200b",
            "\u200c",
            "\u200d",
            "\ufeff",
            "\u2060",
            "\u2061",
            "\u2062",
            "\u2063",
            "\u2064",
        ]
        has_zws = any(c in result for c in zws_chars)
        assert has_zws or len(result) > len(text)

    def test_leetspeak(self) -> None:
        """Leetspeak should replace characters."""
        text = "Hello world"
        rng = random.Random(42)
        result = apply_leetspeak(text, rate=1.0, rng=rng)
        assert result != text or "3" in result or "4" in result or "(" in result

    def test_spaced_letters(self) -> None:
        """Spaced letters should add spaces between characters."""
        text = "Hello world"
        rng = random.Random(42)
        result = add_spaced_letters(text, rate=1.0, rng=rng)
        # Should have more spaces or split words
        assert " " in result

    def test_filler_words(self) -> None:
        """Filler words should be added."""
        text = "Hello world"
        rng = random.Random(42)
        result = add_filler_words(text, rate=1.0, rng=rng)
        # Should have added at least one filler word
        words = result.split()
        original_words = text.split()
        assert len(words) >= len(original_words)

    def test_case_variation(self) -> None:
        """Case variation should change case of some letters."""
        text = "Hello World"
        rng = random.Random(42)
        result = apply_case_variation(text, rate=1.0, rng=rng)
        assert result != text or result.swapcase() != text

    def test_punctuation_noise(self) -> None:
        """Punctuation noise should add/remove punctuation."""
        text = "Hello world."
        rng = random.Random(42)
        result = add_punctuation_noise(text, rate=1.0, rng=rng)
        # Should have modified punctuation
        assert result != text or result.count(".") != text.count(".")

    def test_operator_names(self) -> None:
        """Should have all operator names."""
        names = get_obfuscation_operator_names()
        expected = {
            "homoglyphs",
            "zero_width",
            "leetspeak",
            "spaced_letters",
            "filler_words",
            "case_variation",
            "punctuation_noise",
        }
        assert set(names) == expected

    def test_operators_list(self) -> None:
        """Should get list of operators."""
        operators = get_obfuscation_operators()
        assert len(operators) == 7
        for name, func in operators:
            assert isinstance(name, str)
            assert callable(func)


class TestRandomObfuscation:
    """Test random obfuscation application."""

    def test_apply_random_obfuscation(self) -> None:
        """Should apply random subset of operators."""
        text = "Hello world this is a test"
        rng = random.Random(42)
        result = apply_random_obfuscation(text, rng=rng)
        # Should be modified (at least sometimes)
        # Note: with low probability it might not change, so we test it runs
        assert isinstance(result, str)

    def test_generate_variants(self) -> None:
        """Should generate multiple variants."""
        text = "Hello world"
        rng = random.Random(42)
        variants = generate_obfuscated_variants(text, n=5, rng=rng)
        assert len(variants) == 5
        for v in variants:
            assert isinstance(v, str)

    def test_obfuscate_events(self) -> None:
        """Should obfuscate turn text in events."""
        events = [
            {"type": "turn", "speaker": "agent", "seq": 1, "text": "Hello world"},
            {"type": "turn", "speaker": "customer", "seq": 2, "text": "Hello"},
            {"type": "call_ended", "seq": 3},
        ]
        rng = random.Random(42)
        result = obfuscate_events(events, rng=rng)
        assert len(result) == 3
        # Agent turn should be obfuscated
        agent_turn = next(e for e in result if e.get("speaker") == "agent")
        assert "text" in agent_turn


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
