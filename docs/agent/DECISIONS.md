# DECISIONS

| ID | Date (IST) | Decision | Rationale |
|----|------------|----------|-----------|
| D-001 | 2026-12-03 18:45 | Use directory `voxguard/` and remote `https://github.com/jhapriyansh/voxguard.git` instead of `yubi-challenge-voxguard`. | Explicit user override in Session 1 chat prompt (`AGENTS.md` §3.1 allows explicit chat overrides when logged here). |
| D-002 | 2026-12-03 18:54 | Pin `requirements.lock` and `requirements-dev.lock` with exact `==` versions without macOS-specific `--hash` lines; verify Docker build once Docker Desktop daemon is running. | Host is macOS arm64 Python 3.15 while container target is Linux `python:3.12.16-slim-bookworm`; exact `==` pins resolve cleanly across both platforms without wheel-hash mismatch, and Docker daemon is currently stopped on host. |
