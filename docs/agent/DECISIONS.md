# DECISIONS

| ID | Date (IST) | Decision | Rationale |
|----|------------|----------|-----------|
| D-001 | 2026-12-03 18:45 | Use directory `voxguard/` and remote `https://github.com/jhapriyansh/voxguard.git` instead of `yubi-challenge-voxguard`. | Explicit user override in Session 1 chat prompt (`AGENTS.md` §3.1 allows explicit chat overrides when logged here). |
| D-002 | 2026-12-03 18:54 | Pin `requirements.lock` and `requirements-dev.lock` with exact `==` versions without macOS-specific `--hash` lines; verify Docker build once Docker Desktop daemon is running. | Host is macOS arm64 Python 3.15 while container target is Linux `python:3.12.16-slim-bookworm`; exact `==` pins resolve cleanly across both platforms without wheel-hash mismatch, and Docker daemon is currently stopped on host. |
| D-024-1 | 2026-12-05 01:15 | Fixed streaming engine to return VIOLATION for R-001/R-002 on complete traces with no agent speech. Removed xfail from equivalence tests. | Spec 5.2 requires VIOLATION for missed obligations on complete traces. The bug was in `_record_integrity` setting `degraded=True` for all integrity violations, causing `apply_fail_closed_defaults` to mark obligations INDETERMINATE. Fixed by only setting `degraded=True` for trace unreliability (missing boundaries, conflicts, dead letters, synthesized seqs), not for sequence gaps or length limits. |
