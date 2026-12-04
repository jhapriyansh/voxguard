# PROGRESS
Last updated: 2026-12-04 19:15 IST by Nemotron 3 Ultra

## CURRENT STATE
T-023 complete (`4b298c6`): per-call streaming engine (`StreamingAuditor`, `ReorderBuffer`, `__slots__` `CallState`, `CallVerdict`) passing all 26 P0 rule fixtures, streaming S0 emission, dedupe/conflict detection, and TTL eviction (`make verify`: 68 passed, 1 skipped).
T-024 step 1 complete (`4345f15`): `oracle_lexicon.py` with 14 compiled regex patterns for all P0 rule detectors.
T-024 step 2 complete (`93dfc9f`): reference oracle implementation split across 7 modules (`oracle.py`, `oracle_state.py`, `oracle_detectors.py`, `oracle_expr.py`, `oracle_rules.py`, `oracle_evaluator.py`, `oracle_lexicon.py`). Replaces `eval()` with safe `ExprParser`. All functional tests pass (67 tests). Code hygiene 400-line module limit and 60-line function limit need further splitting of `oracle_rules.py` (769 lines) and `_first_pass` function (122 lines).

## NEXT ACTION
T-024 step 3: Split `oracle_rules.py` into smaller modules to meet 400-line limit, and split `_first_pass` function in `oracle_evaluator.py` to meet 60-line function limit. Then add Hypothesis equivalence tests comparing oracle vs streaming engine (`tests/invariants/test_oracle_equivalence.py`).

## KNOWN RED
Code hygiene: `oracle_rules.py` (769 lines) exceeds 400-line limit; `_first_pass` function (122 lines) exceeds 60-line limit.

## BLOCKERS FOR THE HUMAN
Docker Desktop daemon is not running on host (`docker.sock` absent), so `docker build` / `make run` could not be executed yet; clean local venv install from `requirements.lock` passed.

## HISTORY (newest first)
- 2026-12-04 19:15 IST | T-024-2 | 93dfc9f | Reference oracle implementation across 7 modules, eval() replaced with safe ExprParser.
- 2026-12-04 18:43 IST | T-024-1 | 4345f15 | oracle_lexicon.py with 14 compiled regex patterns for reference oracle.
- 2026-12-04 01:02 IST | T-023 | 4b298c6 | Per-call streaming engine, reorder buffer, dedupe, TTL eviction, and all 26 P0 rule fixture checks green under `make verify`.
- 2026-12-04 00:54 IST | T-022 | 914f261 | Compiled rule templates, default 13-rule P0 pack (`lending_voice_v1.yaml`), and 26 rule fixtures green under `make verify`.
- 2026-12-04 00:48 IST | T-021 | 0d98dc7 | Speaker-scoped detector registry and structural/P0 detectors with INV-11 context-preserving redaction green under `make verify`.
- 2026-12-03 20:06 IST | T-020 | 6da94a3 | Safe expression parser, YAML pack loader with canonical SHA-256 hashing, and `voxguard policy-lint` green under `make verify`.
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
