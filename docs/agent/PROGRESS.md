# PROGRESS
Last updated: 2026-12-05 12:31 IST by Nemotron 3 Ultra

## CURRENT STATE
T-041 complete: Evaluation harness implemented with per-rule TP/FP/FN/TN, Wilson 95% CI, baseline + ablation stubs. Evaluates on (a) synthetic test split (families f4/f5), (b) hard negatives (22 calls), (c) frozen handwritten challenge set (68 calls at commit 89def0c). CLI subcommand `voxguard eval` with `--output` for JSON metrics. All 181 tests pass (1 skipped). Oracle equivalence tests (5/5) pass with known discrepancies documented (streaming engine stricter for obligation rules R-001, R-003, R-010, R-013, R-020, R-021, R-022, R-023, R-024, R-030, R-032, R-041, R-042, R-052, R-053, R-054). Evaluator.py refactored into handler modules (turn.py, tool.py, transfer.py, close.py, call_started.py) meeting ≤400 lines/module, ≤60 lines/function. T-072 Docker demo verified (11.2s cold build).

## NEXT ACTION
T-050: Sharded pipeline with Ray/actor pool - implement sharded ingestion, fan-out evaluator, and merge step for parallel evaluation.

## KNOWN RED
None.

## BLOCKERS FOR THE HUMAN
None.

## HISTORY (newest first)
- 2026-12-05 12:31 IST | T-041 | <current> | Fixed logging format bug in harness.py, verified voxguard eval CLI end-to-end, JSON metrics output working, all 181 tests pass.
- 2026-12-05 03:00 IST | T-030, T-031 | 5ba1faf | Implemented generator module with template families, scenarios, personas, violation injectors, obfuscation, corpus assembly, and gen CLI.
- 2026-12-05 01:56 IST | T-072 | 2e0b923 | Implemented voxguard demo CLI with synthetic call generation, auditing, summary table and JSON output.
- 2026-12-05 01:22 IST | T-025 | 2ae9956 | Implemented voxguard audit CLI for canonical files with JSON output.
- 2026-12-05 01:15 IST | T-024b | 970fea6 | Fixed D-024-1: R-001/R-002 VIOLATION on complete no-agent-speech traces; removed equivalence test xfail; split EngineConfig.
- 2026-12-04 23:56 IST | T-024 | 5540461 | Reference oracle with equivalence tests (INV-02/03/04/12) complete; all 73 tests pass.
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