<!-- lesson: search-and-habits -->
id: search-and-habits
dtg: 202612211855
title: Search and daily habits
order: 140
core: no
requires: first-session
topics: search, fts5, local index, daily habits, forgot a flag, exit code
objective: The user can search the local index and keeps the three daily habits.
anchors: docs/operations/05_getting_to_know_2mod1.md#52-daily-operating-habits, docs/operations/00_what_2mod1_does_for_you.md#04-scope-boundaries-and-excluded-dependencies, docs/operations/05_getting_to_know_2mod1.md#stage-6--fts5-search-peer-review-and-overlay-seams
check: python3 scripts/index-store.py --search overlay
done_when: the check exits 0
commands: python3 scripts/index-store.py --search {term}; git status --short; git pull --ff-only origin main

## more
2mod1 keeps a local full-text index, `.2mod1/index.sqlite3`, over the docs, memory, projects and your overlay. It runs on one Mac with nothing else: no document-database app, no local GPU model, no vector database, and nothing written to your home-folder dotfiles.

Three daily habits:
1. **Search instead of guessing.** When you forget a flag, an exit code or a byte cap, ask the agent to run `python3 scripts/index-store.py --search {term}`, or look in `docs/reference/`.
2. **Reread the fault ledger now and then.** Over weeks, `overlay/personality/exec_a.md` and `exec_b.md` show which mistakes recur (`✗ N×`) and which habits hold (`✓ M×`).
3. **Keep upstream clean.** Local rules go in `overlay/`, never in tracked files. Run `git status --short` before `git pull --ff-only origin main`.

## some
Local index `.2mod1/index.sqlite3` over docs, memory, projects and overlay; no PKM app, GPU model, vector database or dotfile writes. Habits: search with `python3 scripts/index-store.py --search {term}` (or `docs/reference/`); reread the `✗`/`✓` ledgers in `overlay/personality/`; keep local rules in `overlay/` and run `git status --short` before `git pull --ff-only origin main`.

## less
`python3 scripts/index-store.py --search {term}`; ledgers in `overlay/personality/`; `git status --short` before `git pull --ff-only origin main`.
