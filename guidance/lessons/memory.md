<!-- lesson: memory -->
id: memory
dtg: 202612211855
title: Memory, personality and their caps
order: 60
core: yes
requires: law-and-evidence
topics: memory, remember, remember-session, memory.md, personality, fault ledger, ledger, lessons learned
objective: The user can name the three stores, who writes each and their byte caps, and can save a lesson with /remember-session and check the banks.
anchors: docs/operations/01_overview_and_architecture.md#13-three-separate-memory-stores, docs/operations/04_walkthroughs_uc1_to_uc7.md#uc3--memory-curation-and-fail-closed-personality-extraction, docs/operations/05_getting_to_know_2mod1.md#stage-5--memory-curation-and-fault-ledger-growth, docs/reference/02_governance_rules_and_caps.md#25-memory-record-shape
check: python3 scripts/check-memory-banks.py
done_when: the check exits 0 after the user has saved one lesson
commands: /remember-session; python3 scripts/check-memory-banks.py; python3 scripts/extract-personality.py --agent {agent} --check-cap; python3 scripts/extract-personality.py --agent {agent} --transcript {path}

## more
2mod1 keeps agent state in three separate stores, so knowledge does not fork:

1. **Agentic data**: `~/.claude/` and `~/.gemini/`, the harness's own session files. 2mod1 writes nothing there and never sweeps them.
2. **Personality data**: `overlay/personality/exec_a.md` and `exec_b.md`, at most 8,000 bytes each. Each executive writes only its own file: a portrait of how it works and its fault ledger (`✗ N×` failures, `✓ M×` successes).
3. **Shared memory**: `overlay/memory/`, its own Git repository. Durable rules, system quirks and project lessons, shared by both harnesses. Only the active executive writes it (in two-model mode, the one on watch). `MEMORY.md` stays within 17,000 bytes and each `INDEX_*.md` within 24,000 bytes; an index bullet is at most 400 bytes and starts only with `🆕`, `🛑` or `⚠️`. Commits carry the agent's prefix (`solon: ` or `scipio: `).

A rule that a capable model would follow anyway is still kept in shared memory, because a weaker model may read it next.

**Try it.** Ask the agent to run `/remember-session` to store one convention you agreed on today. Then check: `python3 scripts/check-memory-banks.py` should print `MEMORY_OK`, and `python3 scripts/extract-personality.py --agent {agent} --check-cap` should print `CAP_OK` (agent `exec_b` or `exec_a`).

To learn from a past session, give the transcript explicitly: `python3 scripts/extract-personality.py --agent {agent} --transcript {path}`. It never sweeps the harness folders; an unknown format stops with exit 3.

Your name and the learner profile are never saved to memory, `/remember-session` included.

## some
Three stores: agentic data (`~/.claude/`, `~/.gemini/`; 2mod1 never touches it); personality (`overlay/personality/exec_a.md`, `exec_b.md`, 8,000 B each, each executive writes only its own, with its `✗`/`✓` ledger); shared memory (`overlay/memory/`, own Git repo, written by the active or on-watch executive; `MEMORY.md` 17,000 B, `INDEX_*.md` 24,000 B, bullets 400 B starting `🆕`, `🛑` or `⚠️`, commits prefixed `solon: ` or `scipio: `). Derivable rules stay. Save a lesson with `/remember-session`; check with `python3 scripts/check-memory-banks.py` (`MEMORY_OK`) and `python3 scripts/extract-personality.py --agent {agent} --check-cap` (`CAP_OK`). The profile and your name are never saved.

## less
Agentic `~/.claude`/`~/.gemini` (untouched); personality 8,000 B, own file only; shared `overlay/memory/`: `MEMORY.md` 17,000 B, `INDEX_*.md` 24,000 B. `/remember-session`, then `python3 scripts/check-memory-banks.py`.
