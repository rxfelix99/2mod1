---
name: remember-session
description: "Curates durable session lessons into the active memory bank (MEMORY.md, INDEX_*.md, topic records) and, only on explicit user request, runs fail-closed P1-P7 personality extraction."
harness: "both"
metadata:
  node_type: "skill"
  dtg: "202612211842"
  law: "AGENTS.md §I, §II"
---
# Remember Session

1. Verify setup and write authority via `python3 scripts/watch.py --check-writer <agent>` (refuses on a raw clone until `python3 scripts/setup-2mod1.py` initializes `overlay/`).
2. Check `git -C <memory_dir> status` (stop if unexpected dirt exists).
3. Route durable lessons to `<memory_dir>` (`INDEX_*.md` + topic record), keeping `MEMORY.md` ≤ `17,000 B` and every index bullet ≤ `400 B` (4-class compression test on any trim).
4. **Only if the user explicitly requests personality extraction**, run `python3 scripts/extract-personality.py --agent <exec_a|exec_b> --transcript <path>` (fail-closed; never sweep `~/.claude` or `~/.gemini`) and update only your own `overlay/personality/exec_{a,b}.md` (`≤ 8,000 B`).
5. Never read the guided-mode learner profile (`.2mod1/learner_profile.json`), and never write the user's name, that they declined to give one, or their lesson progress into memory or personality, even as seen in the conversation or a transcript: they stay out of memory.
6. Run `python3 scripts/check-memory-banks.py` and commit with `<agent_prefix>: <summary>`.
7. **Hanging items:** list unowned items from the session (deferrals, open questions that no plan step or task owns). Offer each one at a time with one recommended verdict: **Drop** (the default; any hypothetical failure is a drop), **Note** (a first observed occurrence gets a one-line incident record, not a task), **Fold** (add it to a named open step), **Track** (a tracked task only for a repeated failure or the user's direct request).
