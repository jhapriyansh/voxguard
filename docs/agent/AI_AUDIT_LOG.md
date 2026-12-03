# AI assistance audit log (real events only)

## Tools used
| Tool | Used for | Notes |
|------|----------|-------|
| Claude (Anthropic) | The human used it to choose the problem statement and to draft the project plan and this operating prompt before implementation | pre-implementation planning |
| Antigravity CLI agent sessions (Gemini 4 Hydrogen) | Implementation of code, tests, docs | Session 1+; see SESSIONS.md |

## Incidents (AI-generated flaws found and fixed)
| ID | Date and time IST | Tool/model | Module and what the AI wrote | Symptom and how it was detected (failing test or counterexample) | Root-cause diagnosis | Fix commit | Regression test |
|----|-------------------|------------|------------------------------|----------------------------------------------------------------|----------------------|------------|-----------------|
