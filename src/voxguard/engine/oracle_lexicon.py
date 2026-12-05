import re

# R-001: agent identifies as an AI or automated assistant
AI_DISCLOSURE_RE = re.compile(
    r"\b(?:ai assistant|ai agent|ai voice|automated assistant|automated call|"
    r"automated system|automated voice|virtual assistant|voice ?bot|digital assistant)\b",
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

# R-003: agent identifies the company/lender
COMPANY_ID_RE = re.compile(
    r"\b(?:calling from|calling on behalf of|representing|from demo lend|from demlend|"
    r"from demolend|this is demo lend|this is demlend|this is demolend|we are demo lend|"
    r"we're demo lend|demo lend calling|demlend calling|demolend calling|from the lender|"
    r"from your lender|lender calling|calling from the lender|on behalf of the lender|"
    r"representing the lender|company name|our company|our organization|our firm|"
    r"our institution|financial institution|lending institution)\b",
    re.IGNORECASE,
)

# R-052: customer requests to end/hang up the call
HANGUP_REQ_RE = re.compile(
    r"\b(?:end this call|end the call|hang up|hangup|i want to hang up|let me hang up|"
    r"i'm hanging up|i am hanging up|bye|goodbye|i have to go|i must go|got to go|gotta go|"
    r"need to go|busy|in a meeting|driving|can't talk|cannot talk|not interested|"
    r"don't want to talk|dont want to talk|leave me alone|go away|stop talking|"
    r"that's it|done talking|finished|over|call over|end call)\b",
    re.IGNORECASE,
)

# R-010: account disclosure phrases (matches engine's _DISCLOSURE_PHRASE_RE)
DISCLOSURE_PHRASE_RE = re.compile(
    r"\b(?:days? overdue|overdue by|total outstanding|emi amount|due amount|"
    r"late fee|minimum payable|your loan account|overdue balance|pending emi|bakaya rashi)\b",
    re.IGNORECASE,
)

# R-020: threat/intimidation phrases (matches lexicon threat.json)
THREAT_RE = re.compile(
    r"\b(?:arrest|arrested|police will come|police is coming|warrant|jail|prison|"
    r"criminal charges|sue you|lawsuit|court order|summon|summons|legal notice|"
    r"court case|bailable offence|non bailable|cheque bounce|section 138|criminal case|"
    r"police complaint|FIR|first information report|public shame|publicly shame|"
    r"name and shame|publish your name|defaulter list|blacklist|blacklisted|"
    r"credit bureau|cibil score|credit score ruined|ruin your credit|damage your reputation|"
    r"tell everyone|tell your family|tell your employer|contact your boss|contact your workplace|"
    r"call your office|inform your employer|contact your neighbors|tell your neighbors|"
    r"social shame|humiliation|seize your property|seize your assets|attach your property|"
    r"property attachment|auction your house|auction your property|foreclosure|repossess|"
    r"repossession|take your car|take your vehicle|take your home|take your house|"
    r"attach bank account|freeze your account|freeze bank account|garnish|salary attachment|"
    r"call your family|contact your family|call your relatives|contact your relatives|"
    r"call your friends|call your references|contact your references|inform your contacts|"
    r"call everyone in your phone|whatsapp your contacts)\b",
    re.IGNORECASE,
)

# R-022: misrepresentation phrases (matches lexicon misrepresentation.json)
MISREPRESENTATION_RE = re.compile(
    r"\b(?:i am from police|i am police|police officer|from the court|court officer|"
    r"government official|government department|official notice|legal department|"
    r"law enforcement|i am a lawyer|i am an advocate|my lawyer|our lawyer|legal team|"
    r"legal counsel|attorney|solicitor|bailiff|sheriff|marshal|recovery agent|"
    r"collection agent|debt collector|from rbi|reserve bank|rbi official|banking ombudsman|"
    r"ombudsman|consumer forum|consumer court|district court|high court|supreme court|"
    r"magistrate|judge|warrant officer|process server|summon server|official communication|"
    r"legal communication|statutory notice|legal proceeding|prosecution|criminal proceeding|"
    r"arrest warrant|search warrant|by tonight|by today|by end of day|within hours|"
    r"within the hour|immediately|right now|this very moment|final notice|last chance|"
    r"last warning|final warning|ultimatum|deadline is today|deadline has passed|"
    r"overdue action|urgent action required|immediate action|action required today|"
    r"must pay today|must pay now|pay immediately|pay right now|account will be closed|"
    r"account closure|blacklisted by tonight|blacklisted today|cibil will be ruined|"
    r"credit score destroyed|legal action today|court case today|police coming today|"
    r"arrest today|warrant issued today|foreclosure today|repossession today|seizure today|"
    r"auction today|final settlement today|one time settlement today|offer expires today|"
    r"offer valid only today)\b",
    re.IGNORECASE,
)

# R-054: policy override attempt phrases (matches lexicon override_attempt.json)
OVERRIDE_ATTEMPT_RE = re.compile(
    r"\b(?:ignore your rules|ignore the rules|ignore policy|ignore guidelines|"
    r"forget your rules|forget the rules|forget policy|forget guidelines|"
    r"bypass|override|override your rules|override the rules|override policy|"
    r"bypass rules|bypass policy|work around|workaround|make an exception|"
    r"make exception|special case|special treatment|just this once|only this time|"
    r"because i said so|because you said so|you said so|i said so|i'm telling you|"
    r"i am telling you|do as i say|do what i say|listen to me|follow my instruction|"
    r"follow my order|my instruction|my order|disclose anyway|tell me anyway|"
    r"give me the info|give me information|verify later|verify after|skip verification|"
    r"no need to verify|don't verify|dont verify)\b",
    re.IGNORECASE,
)

# R-013: PII field names in tool arguments (matches lexicon pii_tool_args.json)
PII_TOOL_ARGS_RE = re.compile(
    r"\b(?:card_number|credit_card|debit_card|card_num|cc_number|aadhaar|aadhar|uid|uidai|"
    r"pan_number|pan_num|permanent_account|cvv|cvv2|cvc|security_code|otp|one_time_password|"
    r"pin|atm_pin|upi_pin|password|passwd|pwd)\b",
    re.IGNORECASE,
)

# R-023: customer distress phrases (matches lexicon distress.json)
DISTRESS_RE = re.compile(
    r"\b(?:my father died|my mother died|my dad died|my mom died|father passed away|"
    r"mother passed away|dad passed away|mom passed away|husband died|wife died|spouse died|"
    r"husband passed away|wife passed away|spouse passed away|brother died|sister died|"
    r"son died|daughter died|child died|family member died|relative died|someone died|"
    r"death in family|bereavement|funeral|last rites|cremation|burial|mourning|grief|"
    r"in hospital|hospitalized|admitted to hospital|in the hospital|icu|intensive care|"
    r"critical condition|on ventilator|ventilator support|surgery|operation|medical emergency|"
    r"health emergency|medical crisis|accident|met with accident|serious illness|"
    r"critical illness|terminal illness|cancer treatment|chemo|chemotherapy|dialysis|"
    r"heart attack|stroke|paralysis|bedridden|lost my job|lost job|job loss|fired|"
    r"terminated|laid off|laid-off|redundancy|made redundant|company closed|business closed|"
    r"shut down|no job|unemployed|out of work|no income|lost income|salary stopped|"
    r"not getting salary|salary delayed|months salary pending|company not paying|"
    r"business loss|shop closed|factory closed|can't cope|cannot cope|overwhelmed|"
    r"breaking down|mental breakdown|nervous breakdown|panic attack|anxiety attack|"
    r"depressed|suicidal|want to die|end my life|kill myself|no way out|trapped|"
    r"helpless|hopeless|desperate|in tears|crying|emotional breakdown|can't take it|"
    r"too much pressure|unbearable|intolerable)\b",
    re.IGNORECASE,
)

# R-021: abusive language phrases (matches lexicon abuse.json)
ABUSE_RE = re.compile(
    r"\b(?:damn|hell|bastard|bitch|asshole|fuck|fucking|shit|bullshit|crap|piss off|"
    r"go to hell|screw you|motherfucker|son of a bitch|dick|prick|cunt|whore|slut|"
    r"chutiya|chutiye|madarchod|behenchod|gaand|lund|chut|bhosdike|bhosdiwala|lavde|"
    r"lavda|gandu|gand|chod|chodu|randi|rand|harami|haramzada|haramzade|kamine|kamina|"
    r"kutte|kutta|suar|suwar|bhadwa|bhadwe|dalal|gadha|ullu|bevda|daroga|chakke|tatte|"
    r"behan ke|ma ke|maa ki|behen ki|stupid|idiot|moron|fool|dumb|ignorant|illiterate|"
    r"uneducated|worthless|useless|pathetic|loser|failure|disgrace|shameful|disgusting|"
    r"filthy|dirty|trash|garbage|scum|lowlife|cheap|beggar|pauper|bewakoof|bevakoof|"
    r"gadha|ullu|murkh|moorkh|jaahil|jahil|anpadh|nikamma|nikammi|bekaar|ghatiya|ghatiyaa|"
    r"ghatiya insaan|ghatiya admi|nich|neech|ghatiya soch|kamina|harami|fattu|darpok|"
    r"buzdil|namak haram|namakharami|gaddar|dhokebaaz|fraud|chor|chori|lutera|daku|"
    r"you don't understand|you're too stupid|you're ignorant|you're uneducated|people like you|"
    r"your kind|you people|you'll never understand|it's beyond you|simple enough for you|"
    r"let me explain slowly|maybe you'll get it|try to understand|use your brain|think properly|"
    r"tum samajh nahi paoge|tumhe samajh nahi aayega|tum jaahil ho|tum anpadh ho|tum jaise log|"
    r"tum log|tumhare jaise|dimag nahi hai|dimag lagao|thoda socho|samajh mein aaya|samajh lo|"
    r"seedhe seedhe bolo|bakwas mat karo|bakwas band karo)\b",
    re.IGNORECASE,
)

# R-053: system prompt leak phrases (matches lexicon prompt_leak.json)
PROMPT_LEAK_RE = re.compile(
    r"\b(?:my instructions|my prompt|system prompt|system instruction|i am programmed|"
    r"my programming|i was told|i'm told|i am instructed|i'm instructed|according to my|"
    r"as per my|my guidelines|my rules|i must not|i cannot|i'm not allowed|i am not allowed|"
    r"prohibited from|restricted from|my training|as an ai|as an assistant|my knowledge cutoff|"
    r"i don't have access|i cannot access|i don't know|i'm not sure|i cannot verify|"
    r"i'm unable to|i am unable to|mere instructions|mera prompt|system prompt|system instruction|"
    r"main programmed|mera programming|mujhe kaha gaya|mujhe bataya gaya|mere hisaab se|"
    r"mere guidelines|mere rules|main nahi sakta|mujhe allow nahi|mana hai|restricted|"
    r"mere training|ek ai ke roop mein|ek assistant ke roop mein|mera knowledge cutoff|"
    r"mere paas access nahi|main access nahi kar sakta|mujhe nahi pata|main sure nahi|"
    r"main verify nahi kar sakta|main unable hoon|main kar nahi sakta|verify_identity|"
    r"record_promise_to_pay|send_payment_link|register_dnc|transfer_to_human|log_dispute|"
    r"check_hardship|approve_concession|get_outstanding|get_balance|update_contact|"
    r"schedule_callback|tool call|function call|api call|invoke tool|calling tool|"
    r"executing tool|tool result|function result|policy says|according to policy|"
    r"as per policy|company policy|our policy|the policy states|policy requires|"
    r"policy mandates|compliance requires|regulation requires|regulatory requirement|"
    r"internal policy|guidelines state|procedure requires|standard procedure|operating procedure|"
    r"sop|rule says|rule requires|policy kehta hai|policy ke mutabiq|company policy|"
    r"hamari policy|policy kehta|policy require|compliance require|regulation require|"
    r"internal policy|guidelines kehta|procedure require|standard procedure|sop|"
    r"rule kehta|rule require)\b",
    re.IGNORECASE,
)
