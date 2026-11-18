---
name: i-relieve-you
description: "Watch relief part 2 (2mod mode): reads the turnover note, verifies memory bank integrity, and claims the watch marker in overlay/WATCH.md."
harness: "both"
metadata:
  node_type: "skill"
  dtg: "202611180926"
  law: "AGENTS.md §I"
---
# I Relieve You

1. Check `python3 scripts/watch.py --status` (expects `none` or explicit relief handoff).
2. Read `<memory_dir>/project_watch_turnover.md` and `MEMORY.md` / `INDEX_method.md`.
3. Run `python3 scripts/check-memory-banks.py` and `python3 scripts/verify-install.py`.
4. Claim the watch: `python3 scripts/watch.py --set <exec_a|exec_b>`.
5. Confirm active watch status (`python3 scripts/watch.py --status`) and report ready to the Captain.
