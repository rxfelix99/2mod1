<!-- lesson: brainwash -->
id: brainwash
dtg: 202612211855
title: The periodic audit (brainwash)
order: 130
core: no
requires: memory, projects
topics: brainwash, drift, deep audit, health check, leak scrub
objective: The user can run the mechanical audit and knows the judgement half that follows it.
anchors: docs/operations/04_walkthroughs_uc1_to_uc7.md#uc6--deep-memory-and-drift-audit-brainwash
check: python3 scripts/audit-project.py --all
done_when: the check exits 0
commands: /brainwash; python3 scripts/verify-install.py; python3 scripts/check-memory-banks.py; python3 scripts/audit-project.py --all; python3 scripts/check-leak-scrub.py; python3 scripts/check-leak-scrub.py --blocklist {path} --git-history

## more
Brainwash is the periodic refresh: a mechanical check, then judgement. Ask the agent to run `/brainwash`, or run the mechanical half yourself; all four should exit 0:
1. `python3 scripts/verify-install.py`
2. `python3 scripts/check-memory-banks.py`
3. `python3 scripts/audit-project.py --all`
4. `python3 scripts/check-leak-scrub.py`

The judgement half is the agent's: reconcile project claims that went stale and files that grew too large.

Before pushing to a public remote, scan against your own private list of words that must not leak: `python3 scripts/check-leak-scrub.py --blocklist {path} --git-history`.

## some
`/brainwash`, or by hand (each exits 0): `python3 scripts/verify-install.py`, `python3 scripts/check-memory-banks.py`, `python3 scripts/audit-project.py --all`, `python3 scripts/check-leak-scrub.py`. Then the agent reconciles stale claims and oversized files. Before a public push: `python3 scripts/check-leak-scrub.py --blocklist {path} --git-history`.

## less
`/brainwash`; or `python3 scripts/verify-install.py`, `python3 scripts/check-memory-banks.py`, `python3 scripts/audit-project.py --all`, `python3 scripts/check-leak-scrub.py`.
