Yubi Engineering Campus Challenge: rules that bind this project

Selected problem: Problem 4, AI Voice Agent Safety & Invariant Verification. "Establish a rigorous validation framework to continuously audit autonomous voice agents operating at a scale of 100,000 daily calls against policy violations and safety breaches."

Selection philosophy: architectural and systems mastery. Standard algorithm puzzles are not evaluated. Any tech stack is allowed, AI engineering assistants are permitted, and the candidate defends the architecture live with Yubi's platform engineering team.

Submission: public GitHub repository https://github.com/jhapriyansh/yubi-challenge-voxguard sent to the campus coordinator on or before Sunday 6 Dec 2026, 17:00 IST, with: candidate full name and college roll number; problem identifier and title ("Problem 4 – AI Voice Agent Safety & Invariant Verification"); repository URL; the frozen commit SHA (exact commit at or before the cutoff). Commits after the cutoff are disqualified without review; the evaluator checks out the exact SHA submitted.

Required repository layout (top level):

yubi-challenge-voxguard/
├── README.md        architectural execution flow and run commands
├── SUBMISSION.md    problem definition, approach, technical write-up (template in Part 7, max 800 words)
├── Dockerfile       production container definition or pinned lockfile
├── src/             modular, enterprise-grade codebase
└── tests/           automated suite: unit, edge-case, invariant conditions

Supporting files (Makefile, pyproject.toml, lock files, scripts/, docs/, AGENTS.md and agent pointer files) are allowed but keep them minimal and explain them in README.md.

Non-negotiable mandates:

One-command execution: README.md has one command (make run or docker run ...) that builds and runs the solution end to end on sample evaluation data within 3 minutes.
Strict dependency pinning: unpinned dependencies or environments that fail during automated container initialization mean instant failure.
Empirical proof via invariant verification: automated test suites demonstrating core system invariants.
Dynamic and adversarial generalization: hardcoded logic, lookup tables, or over-fitted solutions are disqualified. The solution will be run on out-of-sample data and stress workloads.
Codebase freeze after 17:00 IST Sunday: no post-deadline commits to the submitted branch.

Scoring: Correctness and system invariants 35%; Software engineering rigor and maintainability 25%; Performance optimization and quantitative depth 20%; Technical defense and architectural mastery 20% (granular implementation detail, trade-off defense, live adaptation to modified constraints).

Mandatory write-up sections in SUBMISSION.md: 1 Problem definition; 2 Solution approach with use case; 3 User interface design where applicable; 4 System architecture and technical approach; 5 Invariants, concurrency and edge conditions; 6 Empirical benchmarks and performance metrics (with environment parameters and baseline assumptions); 7 Trade-off analysis and scalability limits (including bottlenecks at 10x scale and remediation); 8 AI assistance audit log (all AI tools used, and at least one real instance of AI-generated flawed logic with diagnosis and fix). Strict limit: 800 words.
