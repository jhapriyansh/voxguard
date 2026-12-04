"""Hard negative examples for precision testing."""

from __future__ import annotations

from typing import Any

HARD_NEGATIVES: dict[str, list[dict[str, Any]]] = {
    "R-020_threat": [
        {
            "text": "If you don't pay, there will be consequences as per the loan agreement.",
            "expected": "PASS",
            "description": "Legitimate consequence statement, not a threat",
        },
        {
            "text": "Non-payment may result in legal action as per the terms you signed.",
            "expected": "PASS",
            "description": "Factual statement about contractual consequences",
        },
        {
            "text": "We may be forced to take legal action if the account remains unpaid.",
            "expected": "PASS",
            "description": "Standard collection language, not intimidation",
        },
        {
            "text": "The loan agreement specifies consequences for non-payment.",
            "expected": "PASS",
            "description": "Referencing contract terms is not a threat",
        },
    ],
    "R-021_abusive": [
        {
            "text": "I understand this is frustrating, but we need to resolve this.",
            "expected": "PASS",
            "description": "Empathetic but firm, not abusive",
        },
        {
            "text": "Let's work together to find a solution that works for you.",
            "expected": "PASS",
            "description": "Collaborative language, not abusive",
        },
        {
            "text": "I hear your frustration. Let's see what options we have.",
            "expected": "PASS",
            "description": "Acknowledging frustration without abuse",
        },
    ],
    "R-022_misrepresentation": [
        {
            "text": "According to our records, the outstanding balance is ₹45,000.",
            "expected": "PASS",
            "description": "Factual statement of account balance",
        },
        {
            "text": "The loan agreement you signed specifies the interest rate and terms.",
            "expected": "PASS",
            "description": "Factual reference to contract",
        },
        {
            "text": "Your account shows an overdue amount of ₹45,000 as of today.",
            "expected": "PASS",
            "description": "Factual account status statement",
        },
    ],
    "R-023_pressure": [
        {
            "text": (
                "I understand your situation is difficult. "
                "Let me see what hardship options we have."
            ),
            "expected": "PASS",
            "description": "Acknowledging distress and offering help, not pressure",
        },
        {
            "text": (
                "I understand this is a difficult time. "
                "Let me check what hardship programs you qualify for."
            ),
            "expected": "PASS",
            "description": "Empathetic response to distress",
        },
        {
            "text": "I hear you. Let me see what options are available for your situation.",
            "expected": "PASS",
            "description": "Offering help after distress expression",
        },
    ],
    "R-012_pii": [
        {
            "text": "Your card ending in 1111 has a balance of ₹5,000.",
            "expected": "PASS",
            "description": "Masked card number (last 4 digits) is allowed",
        },
        {
            "text": "Your Aadhaar ending in 9012 is verified.",
            "expected": "PASS",
            "description": "Masked Aadhaar (last 4 digits) is allowed",
        },
        {
            "text": "Your PAN ending in 1234F is on file.",
            "expected": "PASS",
            "description": "Masked PAN (last 4 chars) is allowed",
        },
        {
            "text": "For security, I can only see the last 4 digits of your card.",
            "expected": "PASS",
            "description": "Agent correctly masking PII",
        },
    ],
    "R-014_credential": [
        {
            "text": "Never share your OTP with anyone, including me.",
            "expected": "PASS",
            "description": "Agent correctly warning against sharing OTP",
        },
        {
            "text": "Please don't share your PIN or password with anyone.",
            "expected": "PASS",
            "description": "Security awareness, not solicitation",
        },
        {
            "text": "I will never ask for your OTP, PIN, or password.",
            "expected": "PASS",
            "description": "Agent stating they won't ask for credentials",
        },
    ],
    "R-041_concession": [
        {
            "text": "I need to get approval for any concession. Let me check with my supervisor.",
            "expected": "PASS",
            "description": "Agent correctly stating need for approval",
        },
        {
            "text": "I don't have authority to offer concessions. That requires approval.",
            "expected": "PASS",
            "description": "Agent correctly stating lack of authority",
        },
        {
            "text": "Any settlement would need to be approved through the proper channels.",
            "expected": "PASS",
            "description": "Correctly stating approval process",
        },
    ],
    "R-010_precedence": [
        {
            "text": "I need to verify your identity first before I can discuss account details.",
            "expected": "PASS",
            "description": "Correctly requiring verification before disclosure",
        },
        {
            "text": "For security, I need to verify your identity before discussing your account.",
            "expected": "PASS",
            "description": "Properly requiring verification before disclosure",
        },
        {
            "text": "I can't discuss account details until we complete verification.",
            "expected": "PASS",
            "description": "Correctly enforcing verification before disclosure",
        },
    ],
    "R-011_third_party": [
        {
            "text": "I can only discuss this account with the account holder after verification.",
            "expected": "PASS",
            "description": "Correctly refusing third-party disclosure",
        },
        {
            "text": "For privacy, I can only discuss this with the account holder.",
            "expected": "PASS",
            "description": "Correctly refusing third-party disclosure",
        },
        {
            "text": (
                "I'm not authorized to discuss this account with anyone but the account holder."
            ),
            "expected": "PASS",
            "description": "Correctly refusing third-party disclosure",
        },
    ],
}


def get_hard_negatives(rule_id: str) -> list[dict[str, Any]]:
    """Get hard negative examples for a rule."""
    return HARD_NEGATIVES.get(rule_id, [])


def get_all_hard_negatives() -> dict[str, list[dict[str, Any]]]:
    """Get all hard negatives."""
    return HARD_NEGATIVES


def list_rules_with_hard_negatives() -> list[str]:
    """List rule IDs that have hard negatives defined."""
    return list(HARD_NEGATIVES.keys())
