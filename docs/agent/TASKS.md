Legend: [ ] open, [~] claimed (add agent name and IST time), [x] done (add short commit hash). Each task is finished only when make verify is green and its acceptance command passes. Schedule (IST): M0 to M2 by Thu 3 Dec night; M3 to M5 by Fri 4 Dec night; M6 to M8 by Sat 5 Dec 22:00 (code complete); M9 to M11 on Sun 6 Dec with freeze by 13:00.

M0: Bootstrap and guardrails
[x] T-000 (0936c5c) Repository scaffolding: pyproject.toml (ruff, mypy strict, pytest markers, coverage config), Makefile with all targets of Spec 5.21, scripts/ (doctor, handoff, verify, session_start), .githooks/pre-commit (blocks secrets patterns such as private keys and tokens, blocks files over 2 MB, runs ruff format check), .githooks/pre-push (runs scripts/deadline_guard.sh, which exits non-zero with an explanatory message when the current time in Asia/Kolkata is after 2026-12-06 17:00:00, and then runs the fast checks). make doctor sets core.hooksPath to .githooks. Acceptance: make doctor && make verify pass on the empty project; pushing works before the deadline.
[x] T-001 (ff162a2) Pinned environment: create requirements.lock and requirements-dev.lock by really resolving them in a clean environment (preferably with hashes), the Dockerfile and .dockerignore. If Docker is available, docker build and docker run a trivial python -m voxguard --version. Acceptance: clean build succeeds; versions pinned with ==.
[x] T-002 (d571abc) Docs skeleton: docs/REPO_MAP.md, docs/DECISIONS.md linkage, docs/LIMITATIONS.md header, SUBMISSION.template.md (from Part 7), and a test tests/test_docs.py that counts SUBMISSION.md words (at most 800), forbids placeholder strings (TODO, TBD, FIXME, XXX, lorem, placeholder) in README.md, SUBMISSION.md and docs/*.md outside docs/agent/, and checks that README contains the single run command.
M1: Schema, validation, text primitives
[x] T-010 (97b0647) Event schema and strict validation with dead-letter output (Spec 5.3, 5.4) plus unit tests for every poison case.
[x] T-011 (4194c0e) Input adapters and autodetect (canonical, transcript, OpenAI-chat, Ultravox-style) with authored fixtures.
[x] T-012 (bf583d5) Text normalization with offset maps (Spec 5.5) and property tests (idempotence of normalization, span mapping correctness).
[x] T-013 (aba1411) Amount extraction (Spec 5.6) with exhaustive and property tests.
[x] T-014 (0a7ad9d) PII detectors, checksums, and redact() (Spec 5.7).
[x] T-015 (b62bd96) Clock abstraction and time zone helpers (customer local time, calendar-day buckets) with tests across zones and DST-free India plus at least two other zones to prove generality.
M2: Policy engine and oracle
[x] T-020 (6da94a3) Safe expression language and policy loader, pack hashing, linter (Spec 5.8).
[x] T-021 (0d98dc7) Detector registry and the structural detectors (verification state, disclosure detection, tool state, amount mentions).
[x] T-022 (914f261) Rule templates and the P0 rules R-001, R-002, R-010, R-011, R-012, R-014, R-024, R-030, R-032, R-040, R-041, R-042, R-050 with positive and negative fixtures.
[x] T-023 (4b298c6) Per-call streaming engine: state machine, reorder buffer, dedupe, closure, verdicts (Spec 5.10).
[x] T-024 (5540461) Reference oracle and equivalence property tests (INV-02, INV-03, INV-04).
[x] T-024b (970fea6) Fix D-024-1: R-001/R-002 return VIOLATION on complete trace with no agent speech; removed xfail from equivalence tests.
[x] T-025 (2ae9956) CLI audit for canonical files, JSON output of findings and verdicts. Acceptance: audit a small fixture folder end to end.
M3: Generator, labels, frozen challenge set
[x] T-030 (5ba1faf) Template families as data files, scenarios and personas (Spec 5.13), deterministic per-call seeding.
[x] T-031 (5ba1faf) Violation injectors for every rule in 5.9 with ground-truth labels; hard negatives; noise operators.
[x] T-032 (d55577e) Corpus assembly with splits (train/dev/test by family), voxguard gen, the committed sample set (50 calls, under 1 MB) and its reproducibility test.
[x] T-033 (89def0c) Authoring of the frozen handwritten challenge set (68 calls with expected findings), committed in its own commit BEFORE T-040 starts. Commit hash 89def0c recorded in DECISIONS.md as freeze point.
M4: Linguistic tier
[x] T-040 (d55577e) Lexical detectors for threat, abuse, misrepresentation, distress, opt-out, human request, dispute, hangup request, wrong person, prompt leak, override attempt, concession promise, credential solicitation, with English and Hinglish lexicons stored as data. Rules R-020, R-021, R-022, R-023, R-052, R-053, R-054, R-013, R-003 implemented with fixtures.
[x] T-041 (d55577e) Scoring harness (voxguard eval): per-rule confusion matrices, Wilson intervals, baseline keyword regex, ablation without normalization. Acceptance: table printed and JSON written.
[ ] T-042 Learned tier (Spec 5.11): features, logistic regression, calibration, training CLI, committed model, retrain reproducibility test, union combiner, INV-14 tests.
M5: Sharded pipeline
[ ] T-050 Router with stable hashing, worker processes with bounded queues, batching, graceful shutdown.
[ ] T-051 SQLite sink with idempotent upserts, dead-letter table, run metadata (pack hash, seed, versions).
[ ] T-052 Cross-call rules R-031 and R-034 evaluated order-independently at the watermark (INV-08).
[ ] T-053 Remaining P1 rules (R-023 distress handling, R-043, R-051) if not already complete.
[ ] T-054 Integration tests: 1, 2, 4, 8 shards give identical output (INV-01, INV-08).
M6: Durability, chaos, drift
[ ] T-060 Durable per-shard ingest log, checkpoints, crash recovery; kill -9 test (INV-07).
[ ] T-061 Chaos harness (duplicates, reordering, drops, delays, poison events, killed worker) and its tests (INV-02, INV-03, INV-04).
[ ] T-062 Drift detection with Wilson intervals, EWMA and CUSUM; null false-alarm test and step-change detection-delay test.
[ ] T-063 Review queue export.
M7: Server, metrics, report UI
[ ] T-070 HTTP server with POST /events, /healthz, /metrics (Prometheus text), /api/summary, /admin/reload (lint-gated hot reload).
[ ] T-071 Static HTML report generator: self-contained, offline, inline SVG, call drill-down with highlighted redacted evidence (Spec 5.15). Screenshot check optional if a headless browser is available; otherwise validate the HTML by parsing and by a smoke test.
[x] T-072 (d55577e) voxguard demo orchestration and make run; minimal end-to-end flow (generate, audit, summarize) verified inside Docker with timing. Acceptance: under 180 seconds from a cold build, ideally under 120.
M8: Benchmarks and profiling
[ ] T-080 Benchmark runner and environment capture (Spec 5.19 items 1 to 3, 6).
[ ] T-081 Quality, calibration and chaos benchmarks (items 3 to 5) over multiple seeds (at least 5 seeds, report means and spread).
[ ] T-082 Profile with cProfile, optimize the top hotspots (precompiled patterns, avoided allocations, optional orjson), re-measure, and record before and after in docs/BENCHMARKS.md. Run the 1,000,000-event memory test and the 100,000-call throughput test.
[ ] T-083 10x scale analysis: run a 1,000,000-call workload if time permits, identify the bottleneck from measurements, write the remediation architecture.
M9: Test hardening
[ ] T-090 Invariant suite complete: INV-01 to INV-15, each with a named test, listed in docs/INVARIANTS.md with run commands; voxguard check-invariants prints the table.
[ ] T-091 Adversarial suite: obfuscation operators, prompt injection transcripts, ReDoS inputs, giant payloads, malformed Unicode, concurrent ingestion stress.
[ ] T-092 Coverage at least 85%, mypy strict and ruff clean, mutation-style sanity check (deliberately break three rules in a scratch branch locally and confirm tests fail; record the result in DECISIONS.md; do not push the broken code).
[ ] T-093 Real AI-defect review: deliberately review the most intricate AI-written modules (reorder buffer, amount extractor, time zone handling, cross-call watermark) against the oracle and with Hypothesis at a larger example budget; log every genuine defect found in AI_AUDIT_LOG.md.
M10: Documentation
[ ] T-100 README.md: purpose, architecture diagram (Mermaid), the single run command, outputs, how to run tests, how to audit your own data, repo layout and why supporting files exist.
[ ] T-101 docs/ARCHITECTURE.md (dataflow, state machines, soundness principle for presence versus obligation rules, shard design), docs/POLICIES.md (all rules, severity, kind, examples), docs/INVARIANTS.md, docs/LIMITATIONS.md (honest), docs/BENCHMARKS.md (generated from JSON).
[ ] T-102 docs/DEFENSE.md: anticipated questions with crisp answers, plus drills for modified constraints: halve the latency budget, 10x volume, add a new rule live (demonstrate editing the YAML, linting and hot reload in under two minutes), new language, new tool added to the agent, switching delivery from at-least-once to exactly-once, adding an LLM judge safely, changed calling hours.
[ ] T-103 SUBMISSION.md rendered from the template and the results JSON by scripts/render_submission.py, at most 800 words including the header.
[ ] T-104 AI_AUDIT_LOG.md finalized with real entries.
M11: Freeze
[ ] T-110 Clean-clone verification: clone the repository fresh into a temporary directory, check out the candidate commit, run make run with timing, and run make verify and make test. Record the result in docs/agent/PROGRESS.md.
[ ] T-111 Final freeze procedure (Part 8).