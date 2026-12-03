# PROGRESS
Last updated: 2026-12-03 19:36 IST by Antigravity CLI (Gemini 4 Hydrogen)

## CURRENT STATE
T-012 complete (`bf583d5`): linear-time text normalization (`src/voxguard/text/normalize.py`) with NFKC, Cf-strip, homoglyph/casefold, spaced-letter rejoin, protected leetspeak folding, run collapse, and exact original-text span mapping (`make verify`: 40 passed, 1 skipped).

## NEXT ACTION
T-013: Implement `src/voxguard/text/numbers.py` (Indian/Western separators, currency markers, k/thousand/lakh/lac/crore, English & Hinglish number words, context-cued bare numbers, date/phone/percentage/loan-ID exclusion) + exhaustive & Hypothesis round-trip property tests in `tests/unit/test_numbers.py`.

## KNOWN RED
none

## BLOCKERS FOR THE HUMAN
Docker Desktop daemon is not running on host (`docker.sock` absent), so `docker build` / `make run` could not be executed yet; clean local venv install from `requirements.lock` passed.

## HISTORY (newest first)
- 2026-12-03 19:36 IST | T-012 | bf583d5 | Deterministic linear-time text normalization with offset maps and Hypothesis idempotence tests green under `make verify`.
- 2026-12-03 19:05 IST | T-011 | 4194c0e | Input format autodetect and canonical/transcript/OpenAI/Ultravox adapters green under `make verify`.
- 2026-12-03 19:01 IST | T-010 | 97b0647 | Event schema dataclasses, strict poison validator, dead letters, and code hygiene tests green under `make verify`.
- 2026-12-03 18:56 IST | T-002 | d571abc | Docs skeleton (`REPO_MAP.md`, `LIMITATIONS.md`, `SUBMISSION.template.md`, `README.md`, `tests/test_docs.py`) green under `make verify`.
- 2026-12-03 18:55 IST | T-001 | ff162a2 | Pinned `requirements.lock` & `requirements-dev.lock`, wrote `Dockerfile` & `.dockerignore`, verified clean-venv install.
- 2026-12-03 18:51 IST | T-000 | 0936c5c | Repository scaffolding, Makefile, scripts, githooks, and minimal package green under `make doctor && make verify`.
- 2026-12-03 18:45 IST | bootstrap | 5d1864b | Initialized repository, protocol, spec, and task list.
