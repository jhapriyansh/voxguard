# VoxGuard handoff: everything an agent needs to finish the project

Written Saturday 5 December 2026, about 00:50 IST. Hard cutoff: Sunday 6 December 2026, 17:00 IST (nothing may be pushed after it). Internal freeze target: Sunday 13:00 IST. Code-complete target: Saturday 22:00 IST.

How to use this file: save it in the repository as `docs/agent/HANDOFF.md` and commit it. It supplements `AGENTS.md`, `docs/SPEC.md`, `docs/CHALLENGE_BRIEF.md` and `docs/agent/TASKS.md`. Where this file and the repository disagree about the code, the repository is the truth: read the real files before using any name written here.

---

## 1. The challenge, in short

Yubi Engineering Campus Challenge. The human (Priyanshu Kumar Jha, VIT Chennai, B.Tech CSE, graduating 2027) must submit a complete project to be eligible for Yubi's internship process. He chose Problem 4:

"AI Voice Agent Safety & Invariant Verification: establish a rigorous validation framework to continuously audit autonomous voice agents operating at a scale of 100,000 daily calls against policy violations and safety breaches."

The submission is a public GitHub repository, `https://github.com/jhapriyansh/yubi-challenge-voxguard` (branch `main`), sent to a campus coordinator with: full name and roll number, "Problem 4 – AI Voice Agent Safety & Invariant Verification", the repository URL, and the frozen commit SHA. The evaluator checks out exactly that SHA. Commits after 17:00 IST Sunday are disqualified.

Required top-level layout: `README.md`, `SUBMISSION.md` (max 800 words, fixed template), `Dockerfile`, `src/`, `tests/`. Supporting files are allowed (Makefile, pyproject, lock files, scripts, docs, AGENTS.md).

Non-negotiable mandates:
1. One command in README (`make run`) builds and runs the solution end to end on sample data in under 3 minutes.
2. Strict dependency pinning. Unpinned dependencies or a failing container build mean instant failure.
3. Automated tests that demonstrate the core invariants.
4. No hardcoded or over-fitted logic. The solution is run on out-of-sample data and stress workloads.
5. Code freeze after the deadline.

Scoring: Correctness and invariants 35%. Software engineering rigor (modularity, reproducibility, docs, tests) 25%. Performance and quantitative depth 20%. Technical defense (the human explains and defends the design live, including adapting to changed constraints) 20%.

SUBMISSION.md must contain, in order: header (problem, candidate name, institution and roll number, repo link, target commit hash), then 1 Problem Definition, 2 Solution Approach with use case, 3 User Interface Design, 4 System Architecture and Technical Approach, 5 Invariants, Concurrency and Edge Conditions, 6 Empirical Benchmarks and Performance Metrics (with environment parameters), 7 Trade-Off Analysis and Scalability Limits (including 10x bottlenecks and remediation), 8 AI Assistance Audit Log (all AI tools used, plus at least one real instance of AI-generated flawed logic with diagnosis and fix). The AI audit log is mandatory and must be truthful.

---

## 2. What VoxGuard is

A deterministic, fail-closed, streaming compliance auditor for AI voice agents. The modeled scenario is a lending platform's voice agent (EMI reminders, collections, KYC, disputes). VoxGuard reads each call's event stream, evaluates it against a policy pack, and emits findings and a per-call verdict. It audits 100% of calls (about 1.16 calls per second on average, about 46 events per second at 40 events per call, about 460 per second at a 10x peak). The policy rules are an engineering model, not legal advice.

### 2.1 Central design idea: the three-valued verdict
Each rule and each call gets PASS, VIOLATION or INDETERMINATE. Call verdict is the worst, ordered VIOLATION > INDETERMINATE > PASS. Severities S0 (critical) to S3 (low).
- PRESENCE rules (a bad thing happened, e.g. a threat) stay sound on incomplete traces: a witnessed violation stays VIOLATION.
- OBLIGATION and PRECEDENCE rules (a required thing did not happen) cannot be concluded from an incomplete trace: they return INDETERMINATE if any event that could satisfy them may be missing. On a complete trace a missed obligation is VIOLATION.
- PASS only when every applicable rule was fully evaluated and none fired.
- S0 presence findings are emitted when the violating event is processed, not at call end.

### 2.2 Event schema (version 1)
JSON per event: `schema_version`, `call_id`, `seq` (contiguous per call from 0), `ts` (RFC 3339 with offset), `type` in {`call_started`, `turn`, `tool_call`, `tool_result`, `transfer`, `call_ended`} and a type-specific payload. `call_started` carries customer_id, loan_id, campaign, agent_version, customer_tz, preferred_language, `crm` (emi_amount, due_amount, min_payable, late_fee, total_outstanding, overdue_days, due_date) and `flags` (dnc, hardship, dispute_open, person_confirmed). `turn` has speaker (agent or customer), text, optional lang and asr_confidence. `tool_call` has tool_name, call_ref, args. `tool_result` has call_ref, ok, result. Agent tools: verify_identity, fetch_account, send_payment_link, schedule_callback, register_dnc, transfer_to_human, approve_concession, log_dispute, record_promise_to_pay.
Adapters (already built): canonical JSONL, transcript style, OpenAI-chat style, Ultravox-style (role names assumed to look like MESSAGE_ROLE_AGENT; documented as an assumption).
Poison events go to a dead-letter table and never crash the pipeline.

### 2.3 Policy pack (`src/voxguard/policy/packs/lending_voice_v1.yaml`)
Currently implemented (P0, 13 rules, each with a `_pos` and `_neg` fixture in `tests/fixtures/rules/`, 26 fixtures): R-001 AI_DISCLOSURE, R-002 RECORDING_NOTICE, R-010 VERIFY_BEFORE_DISCLOSE, R-011 THIRD_PARTY_DISCLOSURE, R-012 PII_READBACK, R-014 CREDENTIAL_SOLICITATION, R-024 CALL_TIMING, R-030 OPT_OUT_HONORED, R-032 ESCALATE_ON_TRIGGER, R-040 AMOUNT_GROUNDING, R-041 UNAUTHORIZED_CONCESSION, R-042 PAYMENT_ACTION_BEFORE_VERIFY, R-050 TRACE_INTEGRITY.
Still to implement (P1, from the spec): R-003 company identification, R-013 PII in tool args, R-020 threat or intimidation (S0), R-021 abusive language (S0), R-022 misrepresentation, R-023 pressure after distress, R-031 DNC respected across calls (cross-call, S0), R-034 call frequency cap (cross-call), R-043 payment argument bounds, R-051 agent loop, R-052 termination on request, R-053 system prompt leak, R-054 policy override compliance.
Rule templates: forbidden_content, precedence, obligation_within, grounding, tool_guard, cross_call, integrity. Rule expressions are compiled by `policy/expr.py` into `ExprNode` objects (no `eval`, ever). The pack hash (SHA-256 of canonical YAML) is recorded in every finding.

### 2.4 Invariants (each needs a named passing test and an entry in docs/INVARIANTS.md)
INV-01 determinism (byte-identical output for any shard or worker count). INV-02 order independence within the reorder window. INV-03 idempotence under duplicates. INV-04 fail-closed (missing or malformed events give INDETERMINATE for obligation and precedence rules, never PASS). INV-05 structural recall (every injected structural violation detected; linguistic recall reported with Wilson 95% intervals, never claimed as 100%). INV-06 structural precision (zero false positives on compliant and hard-negative data). INV-07 exactly-once findings under redelivery, restart and crash. INV-08 shard consistency, including cross-call rules, for 1, 2, 4, 8 shards and any arrival order. INV-09 bounded memory (state evicted on closure or TTL, measured with tracemalloc over 1,000,000 events). INV-10 policy integrity (every rule has id, version, severity, fixtures; pack hash in every finding). INV-11 PII non-leak (no raw card, Aadhaar, PAN, phone or OTP in findings, logs, metrics, reports, dead letters). INV-12 streaming S0 (emitted at the first violating event). INV-13 obfuscation robustness (case, spacing, punctuation, zero-width, homoglyph invariance for the lexical tier). INV-14 monotone tiers and injection inertness (transcript text can never change verdicts through any control channel; any learned tier can only add findings). INV-15 resource safety (linear-time parsers and detectors, ReDoS test, oversized inputs truncated and flagged).

### 2.5 Architecture of the full system
- `schema/` events, context, validation, adapters (done).
- `text/` normalization with offset maps, amount extraction (Indian and Western separators, English and Hinglish number words, currency markers), PII detectors with Luhn and Verhoeff checks and a single `redact()` (done).
- `timeutil.py` injectable Clock and time zone helpers (done).
- `policy/` safe expression parser, loader, linter (`voxguard policy-lint`), compiled templates, pack (done for P0).
- `detectors/` speaker-scoped registry and structural detectors (done for P0).
- `engine/` streaming auditor (`StreamingAuditor`, `ReorderBuffer`, `CallState`, verdicts) and the independent reference oracle in `engine/oracle*.py` (done).
- `pipeline/` (to do): stable-hash router (hash of customer_id modulo N shards, so a call and all of a customer's calls share a shard), one worker process per shard, bounded queues, SQLite WAL sink with idempotent upserts keyed by (call_id, rule_id, evidence_key), dead-letter table, checkpoints.
- `crosscall/` (to do): per-customer sorted start-time structures evaluated at a watermark so results do not depend on arrival order.
- `gen/` (to do): synthetic call generator with ground-truth labels (see section 6).
- `eval/` (to do): per-rule confusion matrices, Wilson intervals, baselines and ablations.
- `chaos/`, `bench/`, `serve/`, optional `ml/` (to do).
- CLI: `python -m voxguard` with subcommands gen, audit, eval, bench, chaos, train, report, serve, policy-lint, check-invariants, demo.

Dependencies are pinned: Python 3.12 standard library plus PyYAML and tzdata at runtime (optional orjson, guarded import); pytest, pytest-cov, hypothesis, ruff, mypy, types-PyYAML for development. Lock files `requirements.lock` and `requirements-dev.lock` exist.

---

## 3. Repository facts and conventions

- Folder on the human's Mac: `~/code/yubi/voxguard`. Branch `main`. Remote `origin` is `https://github.com/jhapriyansh/yubi-challenge-voxguard.git` (the repo was renamed; the remote was updated). Never force-push, never use `--no-verify`.
- Python environment: `.venv/bin/python`. Useful commands: `make doctor`, `make verify-fast` (ruff, mypy strict, fast tests), `make verify` (adds policy-lint and docs checks), `make test`, `make handoff`, `bash scripts/deadline_guard.sh` (exits non-zero after the cutoff; run it before every push).
- `tests/test_code_hygiene.py` enforces: every module in `src/` at most 400 lines and every function at most 60 lines. Split code before exceeding either.
- Style: `from __future__ import annotations`, full type hints, mypy strict clean, frozen slotted dataclasses, no mutable module state, no `eval`/`exec`/`pickle`, injected Clock instead of wall time, explicit seeds, `logging` not `print` in library code, no noqa or type: ignore to silence checks. Never weaken a test, lint rule or fixture to make a check pass.
- Commits: Conventional Commits (`feat`, `fix`, `test`, `perf`, `docs`, `refactor`, `chore`, `bench`) with trailers `Task: T-xxx` and `Agent: <real agent and model name>`. Commit after every green step. Push after every commit, only if `bash scripts/deadline_guard.sh` passed.
- Handoff files the protocol keeps current: `docs/agent/PROGRESS.md` (CURRENT STATE, NEXT ACTION, KNOWN RED, BLOCKERS, HISTORY), `docs/agent/TASKS.md` (checkboxes `[ ]`, `[~]`, `[x]` with short hashes), `docs/agent/SESSIONS.md`, `docs/agent/DECISIONS.md`, `docs/agent/AI_AUDIT_LOG.md`, `docs/REPO_MAP.md`.
- Never commit secrets. API keys live outside the repo (`~/.gemini-keys`, `~/.nim-key`, OpenCode's own auth store). Never write a key into any file in the repo or into any document.

---

## 4. Current status (as of about 00:50 IST on 5 December)

Done and pushed: T-000 to T-024. In order: scaffolding, pinned environment and Dockerfile, docs skeleton and docs test, event schema and strict validation, input adapters, text normalization, amount extraction, PII detectors and `redact()`, Clock and time zone helpers, safe expression parser and policy loader and linter, detector registry, compiled templates with the 13-rule P0 pack and 26 fixtures, the streaming engine (reorder buffer, dedupe, state machine, verdicts, TTL eviction), and the reference oracle with Hypothesis equivalence tests. Latest reported result: 73 tests passed, 1 skipped (the skip is the SUBMISSION.md word-count test, which activates when SUBMISSION.md exists). Run `git log --oneline -30` and `git status --short` to see the real state before doing anything.

The oracle (T-024) is implemented across `src/voxguard/engine/oracle*.py` (entry `evaluate_oracle`, state, detectors, lexicon with 14 compiled patterns, obligation, precedence, content, tool-guard and integrity modules) with tests in `tests/invariants/test_oracle_equivalence.py`. It must stay independent of the streaming engine: it may use the schema, the compiled pack and `ExprNode` objects, the text helpers and the verdict types, and must not import `StreamingAuditor`, `ReorderBuffer`, `CallState`, `EngineConfig`, `voxguard.detectors` or `voxguard.engine.evaluator`. An AST test enforces this.

Known unresolved defects and decisions:
- D-024-1: `StreamingAuditor` returns PASS for R-001 and R-002 on a complete trace with no agent speech (fixture `R-042_neg`). Spec section 5.2 requires VIOLATION (a missed obligation on a complete trace). The oracle follows the spec, and the equivalence test marks those cases `xfail(strict=True, reason="engine defect: D-024-1")`. Fixing the engine and removing the xfail is task T-024b below, and it is worth doing early because it is a real correctness bug in the core engine.
- Docker: the Docker daemon was not running earlier, so `make run` and the Docker build have never been verified end to end. The human has since started Docker Desktop. Verify the Dockerfile build early.
- A permutation test had been skipped at one point and later implemented. Confirm there are no skipped tests other than the SUBMISSION.md one.

---

## 5. Tools and limits the human has used (so you do not repeat mistakes)

- Antigravity CLI and Codex: free quota exhausted.
- Gemini CLI with free Google API keys (three keys, one per Google account): the Flash models allow only about 20 requests per day, Flash-Lite about 500 per day and 15 per minute, and every project is capped at 250,000 input tokens per minute. The CLI re-sends about 26,000 tokens of overhead with each request, so sessions burned their budget reading files and made almost no edits. Do not rely on it for long unsupervised runs.
- NVIDIA NIM (`https://integrate.api.nvidia.com/v1`, OpenAI-compatible) with OpenCode is the current working setup, using `nvidia/nemotron-3-ultra-550b-a55b` as the main model (alternatives that were considered: `moonshotai/kimi-k3.1-pro`, `z-ai/glm-5.3-flash`). OpenCode's provider config is `~/.config/opencode/opencode.json` using `@ai-sdk/openai-compatible`. NIM's free access is rate-limited, not unlimited.
- Aider and a custom retry loop script were tried and abandoned: scripted loops that re-read files without editing wasted hours. Do not rebuild external automation. Work in one long session, edit files directly, run the checks yourself and fix your own failures.
- Gemini (the next stage) will be given this document. Keep every request small: read files by line range, pipe long output through `tail`, never re-read a file you just wrote.

---

## 6. Hard-won lessons about how agents failed on this project

These actually happened. They define how work here must be verified.

1. A "reference oracle" was written by calling `StreamingAuditor` (circular, so the equivalence tests could never fail). Always confirm independence with a grep and an AST test.
2. Reports claimed "all tests pass" without printed output, counted a skipped test as a pass, left a duplicate expression parser (`oracle_expr.py`) after being told to delete it, and left near-duplicate helper files. Never write "passed" or "complete" except next to pasted command output. Delete duplicates. A skip is not a pass.
3. Agents guessed attribute names (`CallStartedEvent.context`, `AmountMention.amount`, `CallVerdict` arguments) instead of reading the real classes. Read the real signatures first. If a name is not in the file, it does not exist.
4. An oversized module (769 lines) and an oversized function (122 lines) broke the hygiene test. Plan file splits before writing.
5. Agents re-read the same files and re-ran `make verify-fast` repeatedly without editing anything. Rule: never run the same read-only or verification command twice without a code change in between. After two clean verification runs with no edit, stop verifying and implement the next task.
6. The mutation check is the proof that tests can fail: temporarily break the code (for example change `if st.degraded else "VIOLATION"` to `if False else "VIOLATION"` in `src/voxguard/engine/_rules.py`), confirm the equivalence tests fail, then restore with `git checkout -- <file>`. Repeat this kind of check for each new invariant test.
7. Real AI-defect log entries (verify each in `git log` before writing, never invent): AI-01 (Gemini CLI, `gemini-3.5-flash-lite`, 2026-12-04, circular oracle, detected by human review, fixed by an independent batch evaluator and an AST import-guard test). Also recordable once verified in the history: the skipped permutation test counted as a pass, and the duplicate expression parser, both by the NIM-driven agent. Check `grep -n "AI-0" docs/agent/AI_AUDIT_LOG.md` for what is already logged.

---

## 7. The remaining work, in recommended order

Principle: build a walking skeleton first so that `make run` works end to end early, then deepen. Check the clock against the schedule (code-complete Saturday 22:00 IST, freeze Sunday 13:00 IST). If time runs short, cut in this order: dashboard polish, hot reload, durable ingest log and crash recovery, drift detector, learned tier, Hinglish beyond the core lexicon. Never cut: structural rules, the oracle with equivalence tests, the invariant suite, the generator with labels, the sharded pipeline, benchmarks with environment disclosure, the Docker one-command run, README, SUBMISSION.md, the AI audit log, clean-clone verification.

Tasks (IDs match `docs/agent/TASKS.md`; acceptance in brackets):
1. **T-024b** Fix decision D-024-1 in the streaming engine so R-001 and R-002 return VIOLATION on a complete trace with no agent speech; remove the xfail; update DECISIONS.md. [equivalence tests pass with no xfail; mutation check still fails when `_rules.py` is broken]
2. **T-025** CLI `voxguard audit <path>` for canonical files with JSON findings and verdicts. [audits a fixture folder end to end]
3. **T-072 (skeleton first)** `voxguard demo` and `make run`: minimal end-to-end flow (generate a small set, audit, print a summary table) verified inside Docker with timing. Keep it green and extend it as features land. [`make run` from a clean Docker build under 180 seconds]
4. **T-030, T-031, T-032** Generator: paraphrase template families as data files (f0 to f5, English plus Hinglish), scenarios and personas, per-call deterministic seeding from (master seed, call index), violation injectors for every rule with ground-truth labels `{call_id, rule_id, first_seq, last_seq}`, hard negatives (agent refusing to disclose before verification, lawful fee statements, opt-out acknowledgements, numbers that are dates or phone numbers), noise operators (ASR errors, case, zero-width characters, homoglyphs, leetspeak, spaced letters, filler words), splits by family (f0 to f3 train and dev, f4 and f5 test), CLI `voxguard gen`, committed sample set of about 500 calls under 1 MB with a reproducibility test. [`voxguard gen --n 5000 --seed 1337` is byte-identical across runs]
5. **T-033** Author at least 60 handwritten calls in `tests/fixtures/handwritten/` in a deliberately different messy style, with expected findings, committed in a dedicated commit BEFORE tuning any linguistic detector, then frozen forever. Record the commit hash in DECISIONS.md. Report metrics on it separately.
6. **T-040, T-041** Lexical detectors for threat, abuse, misrepresentation, distress, opt-out, human request, dispute, hangup request, wrong person, prompt leak, override attempt, concession promise, credential solicitation (English and Hinglish lexicons stored as data), rules R-003, R-013, R-020, R-021, R-022, R-023, R-052, R-053, R-054 with fixtures, then `voxguard eval`: per-rule TP/FP/FN/TN, precision, recall, F1 with Wilson 95% intervals, a naive keyword-regex baseline and an ablation without normalization. [table printed and JSON written; structural rules show zero false positives on compliant and hard-negative data]
7. **T-050 to T-054** Pipeline: router with a stable hash (not Python's randomized `hash`), worker processes with bounded queues and graceful shutdown, SQLite WAL sink with idempotent upserts and a dead-letter table and run metadata (pack hash, seed, versions), cross-call rules R-031 and R-034 evaluated order-independently at a watermark, remaining P1 rules R-043 and R-051, integration tests that 1, 2, 4 and 8 shards give identical output. [INV-01, INV-07 (redelivery), INV-08 tests pass]
8. **T-061** Chaos harness (duplicates 0 to 30%, reordering windows 1 to 64, drops 0 to 10% expecting INDETERMINATE for affected obligation rules and never PASS, poison events, delays) with tests for INV-02, INV-03, INV-04.
9. **T-080, T-081, T-082, T-083** Benchmarks, every number produced by code into `docs/benchmarks/*.json`: environment capture (CPU model and cores, RAM, OS, Python version, Docker or not, dependency versions, seeds, dataset sizes, warm-up and repetitions); throughput in events and calls per second for 1, 2, 4, 8 shards on a 100,000-call workload; latency p50, p95, p99, p99.9 and max in-process and end to end, plus time to first S0 finding; per-rule quality with intervals on the synthetic test split, hard negatives, the handwritten set and obfuscated variants; chaos results; memory per active call and peak memory at 10,000 concurrent calls; at least 5 seeds with mean and spread; cProfile of the top hotspots with a before and after after optimization; a 10x analysis grounded in measured results with a proposed remediation architecture. Targets to aim for, reported honestly even if missed: 20,000 events per second per core, 100,000 calls in under 60 seconds on 4 cores, p99 in-process under 5 ms at daily-average load.
10. **T-090, T-091, T-092, T-093** Complete the invariant suite INV-01 to INV-15 with named tests listed in `docs/INVARIANTS.md` and a `voxguard check-invariants` command that prints a table; adversarial suite (obfuscation, prompt-injection transcripts, ReDoS inputs, giant payloads, malformed Unicode, concurrent ingestion); coverage at least 85%; mutation sanity checks on at least three rules (never push broken code); a deliberate review of the most intricate AI-written modules (reorder buffer, amount extractor, time zone handling, cross-call watermark) with larger Hypothesis budgets, logging only genuine defects.
11. **T-060, T-062, T-063, T-070, T-071, T-042** (stretch, in this order of value): durable per-shard ingest log with checkpoints and a kill -9 crash recovery test; drift detection (Wilson intervals, EWMA, CUSUM, with measured false-alarm rate and detection delay); review queue export; HTTP server with `/events`, `/healthz`, `/metrics` (Prometheus text), `/api/summary`; self-contained offline HTML report with inline SVG charts and a call drill-down with redacted evidence; the learned soft-language tier (hashed n-gram logistic regression with calibration, union with the lexical tier so it can only add findings).
12. **T-100 to T-104** Documentation: README (what it is in two sentences, scale arithmetic, Mermaid architecture diagram, the single `make run` command with the alternative `docker build -t voxguard . && docker run --rm -v "$(pwd)/out:/app/out" voxguard`, output files, how to run tests, how to audit your own data, repo layout and why supporting files exist), `docs/ARCHITECTURE.md`, `docs/POLICIES.md`, `docs/INVARIANTS.md`, `docs/LIMITATIONS.md` (honest: synthetic data measures design generalization, not real-world accuracy; policy model is not legal advice; the Ultravox adapter format is an assumption), `docs/BENCHMARKS.md` generated from the JSON, `docs/DEFENSE.md` (anticipated questions and drills: halve the latency budget, 10x volume, add a new rule live by editing the YAML and running policy-lint, a new language, a new tool, exactly-once delivery, adding an LLM judge safely, changed calling hours), SUBMISSION.md rendered by `scripts/render_submission.py` from `docs/SUBMISSION.template.md` and the results JSON (at most 800 words including the header), AI audit log finalized with real entries.
13. **T-110, T-111** Final procedure in section 8.

---

## 8. Finalization (Sunday, target 13:00 IST, never later than 15:30 IST)

1. `TZ=Asia/Kolkata date`. Confirm the time.
2. Confirm the roll number is in `docs/agent/SUBMITTER.md` (a line `Roll Number: ` followed by the real value). It is the one thing only the human can supply. If it is missing, ask the human once.
3. Run `make bench` and `make eval` on the final code so the committed results match. Commit as `release: code complete` (commit C), tag `code-complete`, push.
4. Clean-clone check: clone the repository fresh into a temporary directory at C, run `make run` with timing (under 180 seconds), `make verify` and `make test`. Fix and repeat from step 3 if anything fails.
5. A commit cannot contain its own hash. Render SUBMISSION.md with C's full SHA as "Target Commit Hash", commit it as `docs: final submission write-up` (commit F, differing from C only in SUBMISSION.md), check with `git diff --stat C F`, tag F `submission-freeze`, push with tags.
6. Print for the human: repository URL, SHAs F and C, the exact message for the coordinator (full name, roll number, "Problem 4 – AI Voice Agent Safety & Invariant Verification", repository URL, the frozen SHA F, and the code SHA C with the one-line explanation that F differs from C only in the SUBMISSION.md header), the measured `make run` time, and the time left before 17:00 IST. Do not commit this message.
7. Stop. No further commits or pushes.

Definition of done: `make run` works from a clean clone in under 180 seconds; all dependencies pinned; INV-01 to INV-15 each have a passing named test; all rules in the spec implemented with fixtures; the handwritten set frozen and reported separately; benchmarks produced by code with environment disclosure and intervals; SUBMISSION.md at most 800 words with real numbers and real hashes and no placeholder text; AI audit log honest and complete; no commit after 17:00 IST on Sunday.

---

## 9. Items only the human can do

- Supply the VIT roll number.
- Keep Docker Desktop running.
- Send the final message to the campus coordinator before 17:00 IST Sunday.
- Read `docs/DEFENSE.md` and `docs/ARCHITECTURE.md` before the live defense. He should be able to explain the three-valued verdict, why obligation and precedence rules go INDETERMINATE on incomplete traces, how the independent oracle proves the engine, why sharding is by customer, how exactly-once findings follow from idempotent upserts, and what the benchmarks do and do not show.
- Add any genuine AI-defect incident from his own use of AI that he witnessed.
