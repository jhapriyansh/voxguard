# PROGRESS
Last updated: 2026-12-03 19:58 IST by Antigravity CLI (Gemini 4 Hydrogen)

## CURRENT STATE
M1 complete (`b62bd96`): schema/validation/adapters, linear-time text normalization with offset maps, monetary amount extractor, Luhn/Verhoeff PII detectors + `redact()`, and Clock/DST-aware timezone helpers (`make verify`: 55 passed, 1 skipped).

## NEXT ACTION
T-020: Implement `src/voxguard/policy/expr.py` (safe recursive-descent parser & evaluator for comparisons, and/or/not, dotted paths, in, literals — no eval), `src/voxguard/policy/loader.py` (YAML pack loading & canonical SHA-256 hashing), and `src/voxguard/policy/lint.py` (linter checks + `voxguard policy-lint` CLI wiring) + unit tests.

## KNOWN RED
none

## BLOCKERS FOR THE HUMAN
Docker Desktop daemon is not running on host (`docker.sock` absent), so `docker build` / `make run` could not be executed yet; clean local venv install from `requirements.lock` passed.

## HISTORY (newest first)
- 2026-12-03 19:58 IST | T-015 | b62bd96 | Injectable Clock abstraction and DST-aware IANA time-zone helpers green across Asia/Kolkata, America/New_York, and Europe/London.
- 2026-12-03 19:56 IST | T-014 | 0a7ad9d | Luhn/Verhoeff PII detectors, credential solicitation detector, and canonical `redact()` green under `make verify`.
- 2026-12-03 19:51 IST | T-013 | aba1411 | Monetary amount extractor with Indian/Western/word/Hinglish forms, negative exclusions, and Hypothesis round-trip tests green under `make verify`.
- 2026-12-03 19:36 IST | T-012 | bf583d5 | Deterministic linear-time text normalization with offset maps and Hypothesis idempotence tests green under `make verify`.
- 2026-12-03 19:05 IST | T-011 | 4194c0e | Input format autodetect and canonical/transcript/OpenAI/Ultravox adapters green under `make verify`.
- 2026-12-03 19:01 IST | T-010 | 97b0647 | Event schema dataclasses, strict poison validator, dead letters, and code hygiene tests green under `make verify`.
- 2026-12-03 18:56 IST | T-002 | d571abc | Docs skeleton (`REPO_MAP.md`, `LIMITATIONS.md`, `SUBMISSION.template.md`, `README.md`, `tests/test_docs.py`) green under `make verify`.
- 2026-12-03 18:55 IST | T-001 | ff162a2 | Pinned `requirements.lock` & `requirements-dev.lock`, wrote `Dockerfile` & `.dockerignore`, verified clean-venv install.
- 2026-12-03 18:51 IST | T-000 | 0936c5c | Repository scaffolding, Makefile, scripts, githooks, and minimal package green under `make doctor && make verify`.
- 2026-12-03 18:45 IST | bootstrap | 5d1864b | Initialized repository, protocol, spec, and task list.
