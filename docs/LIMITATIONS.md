# Limitations and Scope Boundaries

VoxGuard is an engineering compliance-auditing framework modeled on responsible lending-collections and voice-AI safety practices. Policy rules in this repository are an engineering model and do not constitute legal advice.

## Current Scope Notes
- **Synthetic evaluation distributions:** Precision, recall, calibration, and adversarial robustness numbers measure generalization across held-out synthetic template families, noise operators, and the frozen handwritten challenge set, not production carrier audio or live borrower calls.
- **Audio vs. text stream boundary:** VoxGuard audits post-ASR turn transcripts and structured tool events (`asr_confidence` and ASR noise are modeled), not raw PCM audio streams.
- **External adapter formats:** OpenAI-chat and Ultravox-style transcript adapters are implemented from documented role/message conventions and verified against authored fixtures.
- **No LLM in the deterministic tier:** Structural, integrity, and lexical checks contain no LLM calls; any optional judge interface is disabled by default and strictly monotone (can only add findings).
