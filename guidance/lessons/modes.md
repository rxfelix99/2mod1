<!-- lesson: modes -->
id: modes
dtg: 202612211855
title: One model or two
order: 30
core: yes
requires: first-session
topics: one model, two models, 1mod, 2mod, two-model mode, connect gemini, activate solon, gemini account, second executive
objective: The user can say what one-model and two-model mode give, and, holding both plans, can switch to two-model mode and confirm it.
anchors: docs/operations/03_connecting_harnesses_and_agents.md#31-division-of-labor-between-two-executives, docs/operations/03_connecting_harnesses_and_agents.md#32-one-model-baseline-one-plan-you-already-have, docs/operations/03_connecting_harnesses_and_agents.md#33-two-model-watch-upgrade-both-plans-you-already-have, README.md#install-2mod1
check: python3 scripts/watch.py --status
done_when: the check exits 0 and shows the mode the user chose
commands: curl -fsSL https://antigravity.google/cli/install.sh | bash; curl -fsSL https://claude.ai/install.sh | bash; python3 scripts/setup-2mod1.py --mode 2mod; python3 scripts/setup-2mod1.py --mode 1mod --harness {harness}; python3 scripts/verify-install.py; python3 scripts/watch.py --status; agy; claude

## more
**One model (`1mod`).** One executive works alone as the sole writer: {exec_b_name} on Claude Code, or {exec_a_name} on Antigravity. You still get the evidence rules, fault ledgers, byte-capped memory, local search, project tracking and the overlay.

**Two models (`2mod`).** A second vendor's model works as a counterweight, because one model tends to defend its own assumptions when it reviews its own work:
- {exec_a_name} (`exec_a`, Antigravity and Gemini): the broad strategist, suited to architecture and synthesis across documents.
- {exec_b_name} (`exec_b`, Claude Code and Claude): the tactical planner, direct about measured evidence and sharp on code and edge cases.
Two-model mode adds the watch (one executive writes shared memory and projects at a time; the other recharges its quota and reviews) and read-only cross-vendor peer review. It needs both plans, Claude Pro and Google AI Pro; 2mod1 adds no subscription.

**To bring in the second executive** (each command asks the user first):
1. Install the other harness: for Antigravity, `curl -fsSL https://antigravity.google/cli/install.sh | bash`; for Claude Code, `curl -fsSL https://claude.ai/install.sh | bash`.
2. Start it once in this folder (`agy` or `claude`) and sign in with the account that holds the plan. The sign-in happens in the user's browser; only the user can do it.
3. Switch: `python3 scripts/setup-2mod1.py --mode 2mod`. It updates `overlay/2mod1.overlay.toml` and keeps your memory, personality files and projects.
4. Check: `python3 scripts/verify-install.py`, then `python3 scripts/watch.py --status`, which prints the mode and who is on watch.
5. Start a new session, so the two-model files load.

To go back to one model: `python3 scripts/setup-2mod1.py --mode 1mod --harness {harness}`.

Done when `python3 scripts/watch.py --status` exits 0 and shows the chosen mode.

## some
`1mod`: one executive, sole writer; evidence rules, ledgers, capped memory, search, projects and the overlay all work.
`2mod`: adds {exec_a_name} (Gemini, strategist) beside {exec_b_name} (Claude, tactical planner), the watch (one writer at a time) and read-only cross-vendor peer review. Needs Claude Pro and Google AI Pro; no new subscription.
To switch: install the other harness (`curl -fsSL https://antigravity.google/cli/install.sh | bash` or `curl -fsSL https://claude.ai/install.sh | bash`), start it once here and sign in (a browser step only the user can do), run `python3 scripts/setup-2mod1.py --mode 2mod`, check with `python3 scripts/verify-install.py` and `python3 scripts/watch.py --status`, then start a new session. Back: `python3 scripts/setup-2mod1.py --mode 1mod --harness {harness}`.

## less
`1mod` one writer; `2mod` adds the watch and peer review (needs both plans). Install, sign in, `python3 scripts/setup-2mod1.py --mode 2mod`, `python3 scripts/verify-install.py`, `python3 scripts/watch.py --status`, new session.
