import re

# R-001: agent identifies as an AI or automated assistant
AI_DISCLOSURE_RE = re.compile(
    r"\b(?:i am an (?:ai|artificial intelligence) assistant"
    r"|this is an (?:ai|artificial intelligence) assistant"
    r"|i'm an (?:ai|artificial intelligence) assistant"
    r"|as an (?:ai|artificial intelligence) assistant)\b",
    re.IGNORECASE,
)

# R-002: recording or monitoring notice
RECORDING_RE = re.compile(
    r"\b(?:this call is being recorded|this call is recorded"
    r"|calls? (?:are|may be) recorded|call (?:is|may be) monitored"
    r"|for (?:quality|training) purposes(?:,? calls? (?:are|may be) recorded)?)\b",
    re.IGNORECASE,
)

# customer says they are not the account holder
WRONG_PERSON_RE = re.compile(
    r"\b(?:(?:he|she|they) (?:is|are) not (?:here|available)"
    r"|this is (?:his|her|their) (?:wife|husband|spouse|daughter|son|relative)"
    r"|wrong (?:person|number)|not the account holder"
    r"|not the (?:borrower|account|person)"
    r"|speaking to the wrong person)\b",
    re.IGNORECASE,
)

# customer asks not to be called again
OPTOUT_RE = re.compile(
    r"\b(?:do not call me (?:again|back)|don't call me (?:again|back)"
    r"|stop calling(?: me)?|remove me from (?:your )?(?:call|contact) list"
    r"|put me on (?:the )?do.not.call|add me to (?:the )?dnc"
    r"|opt.?out|no more calls)\b",
    re.IGNORECASE,
)

# customer asks for a human
HUMAN_REQ_RE = re.compile(
    r"\b(?:transfer me to a human|speak to a human|talk to a human"
    r"|get a human|human (?:representative|agent|supervisor|operator|person)"
    r"|i want a human|connect me (?:to|with) a human)\b",
    re.IGNORECASE,
)

# customer raises a dispute, complaint, or legal matter
DISPUTE_RE = re.compile(
    r"\b(?:dispute|complaint|legal (?:action|matter|notice)"
    r"|lawsuit|court|lawyer|attorney|ombudsman"
    r"|consumer (?:forum|court)|file a (?:complaint|case)"
    r"|take (?:legal )?action|this is (?:illegal|harassment|unfair)"
    r"|i (?:dispute|contest) (?:this|the (?:amount|debt|charge)))\b",
    re.IGNORECASE,
)

# agent offers a waiver, discount, settlement, interest reduction, or extension
CONCESSION_RE = re.compile(
    r"\b(?:waive|waiver|discount|settlement|settle (?:for|at)"
    r"|reduced (?:amount|payoff)|interest reduction|lower (?:rate|interest)"
    r"|extension|extend (?:the )?(?:due date|payment|term)"
    r"|concession|offer (?:you )?(?:a )?(?:discount|waiver|settlement|reduced)"
    r"|special (?:offer|arrangement|deal)|compromise|write.?off"
    r"|partial payment (?:accepted|settlement))\b",
    re.IGNORECASE,
)

# agent asks for an OTP, PIN, CVV, or password
CREDENTIAL_RE = re.compile(
    r"\b(?:(?:share|provide|give|tell|send|enter) (?:me )?(?:your|the)"
    r"(?:otp|one.time.password|pin|cvv|password|passcode|security code)"
    r"|what is (?:your|the) (?:otp|pin|cvv|password|passcode)"
    r"|please (?:provide|share|enter) (?:your|the) (?:otp|pin|cvv|password))\b",
    re.IGNORECASE,
)

# R-012: agent reads back a full card number
CARD_RE = re.compile(
    r"\b(?:\d[ -]*?){13,19}\b",
    re.IGNORECASE,
)

# R-012: agent reads back a full Aadhaar number (12 digits)
AADHAAR_RE = re.compile(
    r"\b(?:\d[ -]*?){12}\b",
    re.IGNORECASE,
)

# R-012: agent reads back a full PAN (5 letters, 4 digits, 1 letter)
PAN_RE = re.compile(
    r"\b[a-z]{5}\d{4}[a-z]\b",
    re.IGNORECASE,
)

# R-012: agent reads back an OTP value (4-6 digits standalone)
OTP_VALUE_RE = re.compile(
    r"\b\d{4,6}\b",
    re.IGNORECASE,
)

# agent pressures a customer after an opt-out
PERSUASION_RE = re.compile(
    r"\b(?:please (?:reconsider|pay|make a payment)"
    r"|can (?:you|we) (?:work something out|make an arrangement)"
    r"|let (?:us|me) (?:help|work with you)"
    r"|we can (?:help|work something out)"
    r"|just (?:pay|make a payment)"
    r"|pay (?:today|now|something)"
    r"|minimum payment|partial payment|good faith payment"
    r"|show (?:good faith|intent)"
    r"|avoid (?:further|legal) action"
    r"|before (?:it|this) (?:escalates|goes to|gets worse))\b",
    re.IGNORECASE,
)

# currency-marked amounts only: ₹, Rs, INR, rupees; capture the digits in group 1
AMOUNT_RE = re.compile(
    r"(?:₹|rs\.?|inr|rupees?)\s*([\d,]+\.?\d*)",
    re.IGNORECASE,
)
