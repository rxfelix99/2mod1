---
name: i-am-ready-to-be-relieved
description: "Watch relief part 1 (2mod mode): scrubs memory banks, writes a turnover summary, and sets the watch marker in overlay/WATCH.md to none."
harness: "both"
metadata:
  node_type: "skill"
  dtg: "202611180926"
  law: "AGENTS.md §I"
---
# I Am Ready To Be Relieved

1. Verify `2mod` mode and current watch status via `python3 scripts/watch.py --status`.
2. Run `python3 scripts/check-memory-banks.py` and resolve any cap, reachability, or dirty-git issues.
3. Write a concise turnover note in `<memory_dir>/project_watch_turnover.md` (open work, quota posture, pending checks) and commit it.
4. Set the watch marker to `none`: `python3 scripts/watch.py --set none`.
5. Report turnover readiness to the Captain so the oncoming exec can run `/i-relieve-you`.
