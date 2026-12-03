AGENTS.md: Operating protocol for every agent and every session

This repository is built by several AI agents (Antigravity, possibly Claude Code, Codex, Gemini CLI, Cursor, or others) across multiple accounts and sessions, supervised by one human. Any agent may be cut off at any moment. The repository is the only shared memory. Follow this protocol exactly so that the project stays uniform no matter who is working.

3.1 Source-of-truth files
AGENTS.md (this file): how to work.
docs/SPEC.md: what to build. Authoritative.
docs/CHALLENGE_BRIEF.md: the contest rules and scoring.
docs/agent/TASKS.md: the task list with status.
docs/agent/PROGRESS.md: the live handoff note (CURRENT STATE and NEXT ACTION).
docs/agent/SESSIONS.md: one line per session start and end.
docs/agent/DECISIONS.md: every deviation or design choice with reason.
docs/agent/AI_AUDIT_LOG.md: mandatory log of AI tools used and AI-caused defects found.
docs/REPO_MAP.md: one line per module describing its purpose (keep it current). If your chat instructions conflict with these files, these files win, unless the human explicitly overrides them in the current chat, in which case record the override in DECISIONS.md.
3.2 Session Start Checklist (do every time, in order)
cd into the repository root. Run TZ=Asia/Kolkata date. Compute the time remaining to the freeze target (Sun 2026-12-06 13:00 IST) and the hard cutoff (17:00 IST).
git status. If the tree is dirty, a previous agent was cut off: inspect with git diff, keep their work, run make verify; if green commit it as chore: recover uncommitted work from previous session; if red, finish or fix it (do not discard it) and note it in PROGRESS.md.
git pull --rebase origin main.
Read in order: AGENTS.md, docs/agent/PROGRESS.md, docs/agent/TASKS.md, the last 20 lines of docs/agent/SESSIONS.md, git log --oneline -25, docs/REPO_MAP.md. Read docs/SPEC.md sections relevant to the task at hand (re-read fully once at the start of each milestone).
make doctor (checks the toolchain, installs git hooks, verifies remote and branch) then make verify. A red make verify that is not already listed under KNOWN RED in PROGRESS.md must be fixed before anything else.
Append a line to SESSIONS.md: Session N | start <IST time> | agent <name/model> | resuming at <task id>. Commit and push.
Pick the first unchecked task in TASKS.md whose dependencies are satisfied. Mark it [~] with your agent name and the time. Commit and push that change, then begin.
3.3 Work loop
Work in small steps. After EVERY green step (a function with its tests, a doc section, a fixed bug), run make verify-fast, then commit and push. Never hold more than 15 minutes of uncommitted work. Limits can hit without warning.
BEFORE starting a task, update the NEXT ACTION line in PROGRESS.md to state precisely what you are about to do and which files you will touch, and commit that. If you die mid-task, the next agent knows where to look.
Commit message format (Conventional Commits): type(scope): summary, then a blank line and trailers Task: T-xxx and Agent: <name>. Types: feat, fix, test, perf, docs, refactor, chore, bench. Summary in the imperative, under 72 characters.
Push with git push. If rejected: git pull --rebase origin main, resolve conflicts keeping both sides' intent (for docs/agent/* files keep both sets of lines), re-run make verify-fast, push again. Never force.
When a task is finished: tick it [x] in TASKS.md, record the commit hash next to it, update PROGRESS.md, commit, push.
If you are told, or suspect, that your limit is close: run make handoff immediately. It runs the fast checks, writes the handoff note, commits everything (as wip: if checks are red, with the failure listed under KNOWN RED) and pushes.
Never leave main with broken Docker or an unpinned dependency. wip: commits are allowed to be red only if PROGRESS.md KNOWN RED explains it; the freeze must be fully green.
If two agents might run concurrently, the claim in TASKS.md ([~] with name and time) decides who owns a task. Do not touch a task claimed within the last 3 hours by someone else; pick another.
3.4 Engineering conventions (uniform across agents)
Python 3.12. Runtime dependencies kept minimal (see Spec section 5.18). Everything pinned exactly.
Type hints everywhere; mypy --strict clean on src/. ruff for lint and format with the configuration in pyproject.toml. Do not change lint settings to make code pass.
Immutable event objects (@dataclass(frozen=True, slots=True)). No mutable module-level state. No eval, exec, pickle, or yaml.load (use yaml.safe_load) on any input.
Deterministic by construction: no reliance on dict/set ordering for output, no wall-clock in logic (inject a Clock), every random source takes an explicit seed (random.Random(seed)).
Functions under 60 lines, modules under 400 lines, one responsibility per module. Each module starts with a docstring stating its purpose and the invariants it upholds.
Logging via the logging module only; never print inside library code (the CLI may print).
Tests accompany every feature in the same commit. A bug fix always adds a regression test that fails without the fix.
Any text or file written by the system must never contain raw PII (see invariant INV-11).
Keep docs/REPO_MAP.md current whenever you add, move or delete a module.
3.5 PROGRESS.md format (keep it short; rewrite the top sections, append to the history)
# PROGRESS
Last updated: <IST timestamp> by <agent>
## CURRENT STATE
<3 to 6 lines: what works, what is the latest milestone, test counts>
## NEXT ACTION
<exact next step, file paths, commands, expected result>
## KNOWN RED
<failing checks and why, or "none">
## BLOCKERS FOR THE HUMAN
<only things only the human can do, or "none">
## HISTORY (newest first)
<one line per finished task: time, task id, short hash, one-sentence result>
3.6 Honesty and anti-cheating rules
Benchmarks and metrics are produced only by make bench / make eval writing JSON into docs/benchmarks/. Documents quote those files. Never type a metric by hand.
Never tune detectors against tests/fixtures/handwritten/ (the frozen challenge set; see Spec 5.14). If a case there fails, generalize the detector in a principled way and log the change in DECISIONS.md. Never special-case the text.
Never claim a guarantee that tests do not demonstrate. State limitations plainly in docs/LIMITATIONS.md.
AI_AUDIT_LOG.md records REAL events only (see Part 7, section 7.4). If an AI-generated bug is found and fixed, log it at that moment with the failing test, diagnosis, and fix commit. Never invent an incident.
3.7 Decision-making without the human

Do not stop to ask questions. When the spec is ambiguous, choose the option that (1) preserves the invariants, (2) is easiest to explain in two sentences, (3) is cheapest to test; record it in DECISIONS.md and move on. The only things you may ask the human are: the roll number (once), push authentication or missing-repository problems, and Docker or tooling that only they can install.

3.8 Cut list if time runs short (cut from the top; never cut the bottom)
Dashboard polish beyond the static report
Hot reload of policy packs
Durable ingest log and crash recovery (keep the idempotent sink)
Drift detector
Learned classifier tier (keep lexical tier)
Hinglish coverage beyond the core lexicon NEVER CUT: structural rules, the reference oracle with equivalence tests, the invariant test suite, the generator with labels, the sharded pipeline, benchmarks with environment disclosure, Docker one-command run, README, SUBMISSION.md, AI audit log, clean-clone verification.
