<!-- DTG: 202611211146 -->
# Chapter 2 — Installation and Setup

## 2.1 Prerequisites
On a standard macOS node:
- `git` (2.30+) and `python3` (3.9+ with SQLite FTS5; stock macOS `/usr/bin/python3` 3.9.6 via Xcode Command Line Tools works)
- At least one consumer harness:
  - **Claude Code CLI** (`claude`, \$20/month Claude Pro; `curl -fsSL https://claude.ai/install.sh | bash`, ensure `~/.local/bin` is on `PATH`) for `Scipio` (`exec_b`), or
  - **Google Antigravity CLI** (`agy`, \$20/month Google AI Pro; `curl -fsSL https://antigravity.google/cli/install.sh | bash` — `2mod1` scripts invoke the CLI directly; the Antigravity desktop App is optional) for `Solon` (`exec_a`), or both for `2mod` mode.

## 2.2 Clone and Initialize

**BEFORE YOU RUN:** Confirm `git --version` and `python3 --version` succeed.
**DO:**
```bash
git clone https://github.com/rxfelix/2mod1.git
cd 2mod1
python3 scripts/setup-2mod1.py --mode 1mod --harness claude
```
*(Pass `--mode 2mod` if both `claude` and `agy` are installed; pass `--with-example-overlay` to copy `overlay.example/` into `overlay/`.)*

**EXPECT:**
- `SYNCED:` skill count printed.
- `FTS5_INDEX_OK:` document count printed.
- `VERIFY_OK:` byte totals and `fts5=True` printed.
- `git status --short` returns **empty** output.

## 2.3 What `setup-2mod1.py` Creates
- `overlay/2mod1.overlay.toml` — local mode and path overrides.
- `overlay/WATCH.md` — single active `**On watch: <Agent>**` marker.
- `overlay/personality/exec_a.md` and `exec_b.md` — copied from `personality/{solon,scipio}.template.md`.
- `overlay/memory/` — initialized as its own local git repository seeded from `memory/`.
- `overlay/projects/` — seeded with `_template/` and `sample_onboarding/`.
- `.claude/skills/` and `.agents/skills/` — compiled from `skills/` (plus `overlay/skills/` if present).
- `.2mod1/index.sqlite3` — deterministic SQLite FTS5 search index.

## 2.4 Verifying Sentinels and Caps

**DO:**
```bash
python3 scripts/verify-install.py
```
**EXPECT:** Exit code `0`, `VERIFY_OK`, combined always-on bytes `≤ 55000`, and `fts5=True`.
