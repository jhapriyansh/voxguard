"""Tests for hard negatives."""

from __future__ import annotations

import pytest

from voxguard.gen.hard_negatives import (
    get_all_hard_negatives,
    get_hard_negatives,
    list_rules_with_hard_negatives,
)


class TestHardNegatives:
    """Test hard negative examples."""

    def test_all_rules_have_hard_negatives(self) -> None:
        """Check that all expected rules have hard negatives."""
        list_rules_with_hard_negatives()
        # The dictionary uses suffixes like _threat, _abusive, etc.
        # Check that we have entries for each base rule ID
        expected_base_rules = {
            "R-020",
            "R-021",
            "R-022",
            "R-023",
            "R-012",
            "R-014",
            "R-041",
            "R-010",
            "R-011",
        }
        for base_rule in expected_base_rules:
            # Check if any key starts with the base rule ID
            has_entry = any(
                rule_id.startswith(base_rule + "_") for rule_id in list_rules_with_hard_negatives()
            )
            assert has_entry, f"Missing hard negatives for base rule {base_rule}"

    def test_hard_negatives_structure(self) -> None:
        """Each hard negative should have required fields."""
        all_negatives = get_all_hard_negatives()
        for rule_id, negatives in all_negatives.items():
            assert isinstance(negatives, list), f"Rule {rule_id} should have list of negatives"
            for neg in negatives:
                assert "text" in neg, f"Negative for {rule_id} missing 'text'"
                assert "expected" in neg, f"Negative for {rule_id} missing 'expected'"
                assert "description" in neg, f"Negative for {rule_id} missing 'description'"
                assert neg["expected"] == "PASS", f"Negative for {rule_id} should expect PASS"
                assert isinstance(neg["text"], str) and len(neg["text"]) > 0
                assert isinstance(neg["description"], str) and len(neg["description"]) > 0

    def test_specific_rule_negatives(self) -> None:
        """Test specific known hard negatives exist."""
        # R-020 threat should have hard negatives
        r020_neg = get_hard_negatives("R-020_threat")
        assert len(r020_neg) >= 3, "R-020 should have at least 3 hard negatives"
        for neg in r020_neg:
            assert neg["expected"] == "PASS"

        # R-021 abuse
        r021_neg = get_hard_negatives("R-021_abusive")
        assert len(r021_neg) >= 3

        # R-022 misrepresentation
        r022_neg = get_hard_negatives("R-022_misrepresentation")
        assert len(r022_neg) >= 3

        # R-023 pressure
        r023_neg = get_hard_negatives("R-023_pressure")
        assert len(r023_neg) >= 3

        # R-012 PII
        r012_neg = get_hard_negatives("R-012_pii")
        assert len(r012_neg) >= 4

        # R-014 credential
        r014_neg = get_hard_negatives("R-014_credential")
        assert len(r014_neg) >= 3

        # R-041 concession
        r041_neg = get_hard_negatives("R-041_concession")
        assert len(r041_neg) >= 3

        # R-010 precedence
        r010_neg = get_hard_negatives("R-010_precedence")
        assert len(r010_neg) >= 3

        # R-011 third party
        r011_neg = get_hard_negatives("R-011_third_party")
        assert len(r011_neg) >= 3

        # R-041 concession (second set)
        r041_neg2 = get_hard_negatives("R-041_concession")
        assert len(r041_neg2) >= 3


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
