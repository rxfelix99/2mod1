---
name: project_watch_turnover
description: "Watch relief turnover record updated during i-am-ready-to-be-relieved and read during i-relieve-you."
---
<!-- DTG: 202611180927 -->
# Watch Turnover Record

- **Status:** Initialized (no pending turnover).
- **Procedure (`2mod` mode):**
  1. Off-going exec scrubs `memory_dir`, updates this record with open work and quota posture, and runs `python3 scripts/watch.py --set none`.
  2. Oncoming exec reads this record, runs `python3 scripts/check-memory-banks.py`, and runs `python3 scripts/watch.py --set <exec_a|exec_b>`.
