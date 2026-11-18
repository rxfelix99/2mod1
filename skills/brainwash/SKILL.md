---
name: brainwash
description: "Runs a deep mechanical and epistemic audit across memory banks, byte caps, skill twin parity, active projects, and optional leak-scrub rules."
harness: "both"
metadata:
  node_type: "skill"
  dtg: "202611180926"
  law: "AGENTS.md §I, §II"
---
# Brainwash (Deep Audit)

1. Run mechanical checks:
   - `python3 scripts/verify-install.py`
   - `python3 scripts/check-memory-banks.py`
   - `python3 scripts/audit-project.py --all`
   - `python3 scripts/check-leak-scrub.py`
2. Refresh context by reading `MEMORY.md`, `INDEX_method.md`, and `INDEX_tooling.md`.
3. Reconcile any stale project claims, broken wikilinks, or oversized files (`MEMORY.md`, `INDEX_*.md`, `personality/*.md`) using the 4-class compression test.
4. Commit clean memory updates and report findings concisely.
