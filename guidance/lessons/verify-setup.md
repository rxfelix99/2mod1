<!-- lesson: verify-setup -->
id: verify-setup
dtg: 202612311633
title: Check your setup
order: 20
core: yes
requires: first-session
topics: verify-install, verify the install, installed correctly, sentinel, sentinels, byte budget, what loaded, what did setup create
objective: The user can run verify-install, read its result, and say what setup created and what each harness adds from the user's own layer.
anchors: docs/operations/02_installation_and_setup.md#21-prerequisites-on-a-standard-mac, docs/operations/02_installation_and_setup.md#22-repository-clone-and-initialization, docs/operations/02_installation_and_setup.md#23-files-created-by-setup, docs/operations/02_installation_and_setup.md#24-verification-of-sentinels-and-byte-caps, docs/operations/03_connecting_harnesses_and_agents.md#34-verification-of-workspace-only-loading, docs/operations/05_getting_to_know_2mod1.md#stage-1--startup-load-and-byte-budget-inspection
check: python3 scripts/verify-install.py
done_when: the check exits 0
commands: python3 scripts/verify-install.py; git status --short; python3 scripts/extract-personality.py --agent {agent} --verify-load-prompt; /context

## more
Setup has already run, or this session could not have started guided mode. This lesson checks it and says what it made.

What 2mod1 needs: macOS 13 or later, git 2.30 or later, python3 3.9 or later with SQLite FTS5 (the stock macOS python3 works with no Homebrew packages), and at least one harness: Claude Code (`claude`, with Claude Pro or higher) or Antigravity (`agy`, with Google AI Pro).

What setup created, all git-ignored:
- `overlay/2mod1.overlay.toml`: your local settings, merged over `2mod1.toml`.
- `overlay/WATCH.md`: the one "On watch" marker.
- `overlay/OVERLAY_LAW.md`: your own rules, loaded every turn after `AGENTS.md`; setup never overwrites yours.
- `overlay/personality/exec_a.md` and `exec_b.md`: each executive's portrait and fault ledger.
- `overlay/memory/`: the shared memory, its own Git repository.
- `overlay/projects/`: with `_template/` and `sample_onboarding/`.
- `.claude/skills/` and `.agents/skills/`: the skills, compiled for each harness.
- `.2mod1/index.sqlite3`: the local search index.

Run the check: `python3 scripts/verify-install.py`. It should exit 0 and print `VERIFY_OK`, with the always-on files within 55,000 bytes combined, Antigravity's expanded `GEMINI.md` within 24,000 bytes, skill parity `OK` and `fts5=True`; the `guidance:` line shows your guided-mode level and how to change it. Then `git status --short` should print nothing: setup changed no tracked file.

Why the byte limits matter: a harness silently drops an oversized rule file, with no error. Each always-on file ends in a `SENTINEL-` token, so a missing sentinel shows a file that did not load.

2mod1 writes nothing to `~/.claude/` or `~/.gemini/`; its own law, skills and memory load from this folder. Each harness still adds your user layer: your global instruction file, personal skills, account connectors and MCP servers. On Claude Code, `/context` shows the loaded files: this workspace's `CLAUDE.md`, `AGENTS.md`, `roleplay_law.md` and `overlay/` files should appear, and any other memory file listed comes from your user layer, not from 2mod1. For a tool-free probe, `python3 scripts/extract-personality.py --agent {agent} --verify-load-prompt` (agent `exec_b` for Claude Code, `exec_a` for Antigravity) prints prompts that ask the agent to report each sentinel.

Done when `python3 scripts/verify-install.py` exits 0; the tutor records it with `lesson check verify-setup`.

## some
Needs: macOS 13+, git 2.30+, python3 3.9+ with FTS5, and `claude` or `agy`.

Setup made, all git-ignored: `overlay/2mod1.overlay.toml` (settings), `overlay/WATCH.md`, `overlay/OVERLAY_LAW.md` (your rules), `overlay/personality/`, `overlay/memory/` (own Git repo), `overlay/projects/` (with `sample_onboarding/`), the compiled skills, and `.2mod1/index.sqlite3`.

Check: `python3 scripts/verify-install.py` exits 0 with `VERIFY_OK`, always-on bytes within 55,000, expanded `GEMINI.md` within 24,000, skill parity `OK`, `fts5=True`; `git status --short` prints nothing. A missing `SENTINEL-` token means a file did not load. 2mod1 writes nothing to `~/.claude/` or `~/.gemini/`, but each harness still adds your own user layer: see `/context`, or `python3 scripts/extract-personality.py --agent {agent} --verify-load-prompt`.

## less
`python3 scripts/verify-install.py`: exit 0, `VERIFY_OK`, 55,000 B combined, 24,000 B expanded `GEMINI.md`, `fts5=True`. `git status --short` empty. Load probe: `python3 scripts/extract-personality.py --agent {agent} --verify-load-prompt`; Claude Code: `/context`.
