# VoxGuard

VoxGuard is a deterministic, fail-closed, streaming compliance auditor for autonomous AI voice agents operating at lending-platform scale (100,000+ daily calls). It combines a versioned YAML policy engine, streaming per-call state machines with bounded reorder buffers, a reference oracle for equivalence verification, a synthetic-call generator with ground-truth labels, a calibrated learned soft-language tier, a sharded pipeline, chaos fault injection, benchmarks, and an offline audit report.

## Quick Run

```bash
make run
```

Status: under construction, see [docs/agent/PROGRESS.md](docs/agent/PROGRESS.md).
