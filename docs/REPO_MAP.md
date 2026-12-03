# Repository Map

Authoritative map of modules, documentation, and operational scripts in VoxGuard. Design choices and overrides are logged in [docs/agent/DECISIONS.md](agent/DECISIONS.md).

## Top-Level Files
- `pyproject.toml` — Build metadata, strict `mypy` and `ruff` config, `pytest` markers, coverage rules.
- `Makefile` — Standard automation targets (`setup`, `doctor`, `verify`, `test`, `eval`, `bench`, `train`, `report`, `run`, `demo`, `handoff`, `freeze-check`).
- `Dockerfile` & `.dockerignore` — Reproducible non-root Python 3.12 container image.
- `requirements.lock` & `requirements-dev.lock` — Exact `==` pinned runtime and development dependencies.
- `AGENTS.md` — Shared multi-agent operating protocol (with `CLAUDE.md`, `GEMINI.md`, `.cursorrules`, `.github/copilot-instructions.md` pointing to it).

## Documentation (`docs/`)
- `docs/CHALLENGE_BRIEF.md` — Contest rules, required layout, and scoring rubric.
- `docs/SPEC.md` — Authoritative technical specification.
- `docs/REPO_MAP.md` — This module and file index.
- `docs/LIMITATIONS.md` — Honest scope boundaries, assumptions, and failure modes.
- `docs/SUBMISSION.template.md` — Deterministic template rendered into `SUBMISSION.md`.
- `docs/agent/` — Live handoff logs (`TASKS.md`, `PROGRESS.md`, `SESSIONS.md`, `DECISIONS.md`, `AI_AUDIT_LOG.md`, `SUBMITTER.md`).

## Scripts & Hooks
- `scripts/doctor.sh` — Validates toolchain, configures `.githooks`, checks remote and deadline.
- `scripts/verify.sh` — Runs `ruff`, `mypy --strict`, `policy-lint` (when pack exists), and quick `pytest`.
- `scripts/deadline_guard.sh` — Blocks pushes after the hard deadline (`2026-12-06 17:00:00 IST`).
- `scripts/handoff.sh` — Fast check + checkpoint commit + push for session handoff.
- `scripts/session_start.sh` — Prints session orientation status.
- `.githooks/pre-commit` & `.githooks/pre-push` — Enforces secret/size limits, formatting, deadline, and fast verification.

## Source Package (`src/voxguard/`)
- `src/voxguard/__init__.py` — Package version metadata (`__version__`).
- `src/voxguard/__main__.py` — Module entry point (`python -m voxguard`).
- `src/voxguard/cli.py` — Command-line interface with deterministic exit codes.
- `src/voxguard/timeutil.py` — Injectable `Clock` protocol (`SystemClock`, `ManualClock`) and IANA time-zone helpers.
- `src/voxguard/schema/context.py` — Immutable `CrmSnapshot`, `CallFlags`, and `CallContext`.
- `src/voxguard/schema/events.py` — Immutable canonical v1 event dataclasses, `DeadLetter`, and body digest.
- `src/voxguard/schema/builders.py` — Per-event-type validators, bounds checks, and `ValidationErrorCode`.
- `src/voxguard/schema/validation.py` — Strict JSON/UTF-8 decoding and poison-event quarantine.
- `src/voxguard/schema/adapters/common.py` — Metadata coercion and deterministic timestamp/seq synthesis helpers.
- `src/voxguard/schema/adapters/detect.py` — Format autodetection across canonical, transcript, OpenAI-chat, and Ultravox.
- `src/voxguard/schema/adapters/formats.py` — Format converters emitting validated canonical events.
- `src/voxguard/text/_homoglyphs.py` — Immutable homoglyph, punctuation, and leetspeak folding tables.
- `src/voxguard/text/_number_words.py` — Immutable English/Hinglish number-word, currency, and context-cue vocabularies.
- `src/voxguard/text/normalize.py` — Linear-time text normalization with per-character original offset maps.
- `src/voxguard/text/numbers.py` — Deterministic monetary amount extractor with Indian/Western/word/Hinglish support.
- `src/voxguard/text/pii.py` — Luhn/Verhoeff PII detectors, credential solicitation detector, and canonical `redact()`.
- `src/voxguard/policy/expr.py` — Safe recursive-descent expression parser and evaluator (no eval).
- `src/voxguard/policy/loader.py` — YAML policy pack loader with deep immutability and canonical SHA-256 hashing.
- `src/voxguard/policy/lint.py` — Static policy pack linter (`voxguard policy-lint`).
- `src/voxguard/policy/templates.py` — Compiled rule templates and pack compiler.
- `src/voxguard/policy/packs/lending_voice_v1.yaml` — Default lending voice-agent compliance policy pack.
- `src/voxguard/detectors/registry.py` — Speaker-scoped detector registry and redacted `Match` model.
- `src/voxguard/detectors/structural.py` — Structural/P0 detectors (disclosure, amounts, PII, credentials, opt-out, dispute, concession).
- `src/voxguard/engine/verdict.py` — Three-valued verdict model (`PASS`, `INDETERMINATE`, `VIOLATION`) and redacted `Finding`.
- `src/voxguard/engine/reorder.py` — Bounded per-call `ReorderBuffer` and `(call_id, seq)` deduplication.
- `src/voxguard/engine/call_state.py` — `__slots__`-backed per-call state machine for bounded memory.
- `src/voxguard/engine/_rules.py` — Rule-template evaluation helpers for turns and tool calls.
- `src/voxguard/engine/_closure.py` — End-of-call obligation, integrity, and fail-closed verdict finalization.
- `src/voxguard/engine/evaluator.py` — `StreamingAuditor` with streaming S0 emission and TTL eviction.
