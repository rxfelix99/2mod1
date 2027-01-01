<!-- DTG: 202701010156 -->
# 2mod1

> **Lay Down the Law.**
> *Epistemic verification, hard-capped memory, empirical fault ledgers, and watch-relief governance for Claude Code and Google Antigravity.*

`2mod1` is a standalone, workspace-scoped governance skeleton for macOS: **two models, one law, one writer at a time.** It runs in a plain Git folder using stock macOS Python 3.9+ and SQLite Full-Text Search 5 (FTS5). It runs on the consumer plans you already pay for, and adds no subscription or fee of its own. **1-model mode** needs one of them (Claude Pro via `claude` or Google AI Pro via `agy`); **2-model mode** uses both, with sequential watch relief (`Solon` and `Scipio`) and read-only cross-vendor peer review.

---

## What Will This Do for Me?

Software engineering agents rely on compilers and test suites to catch mistakes. Non-code work (systems administration, architecture, research, and technical writing) has no compiler. Left to default prompts, models invent stale settings from recall, silently drop oversized instruction files, repeat mistakes despite repeated prose rules, and overwrite each other's files.

`2mod1` puts an auditable operating structure around your workspace:
- **Grounded claims:** Agents retrieve facts from disk and label `[measured]` vs. `[inferred]`, state what a failing check prints before running it, and leave `Observed:` blank until you paste real console output.
- **Fault counters that graduate to hooks:** Each executive tracks live `✗ N× / ✓ M×` counters in its workspace personality ledger (`≤ 8,000 B`); repeated prose failures (`✗ 3×`) become mechanical pre-tool checks.
- **Hard physical byte ceilings:** Strict per-file limits (`AGENTS.md ≤ 15,000 B`, bootstraps `≤ 5,000 B`, `MEMORY.md ≤ 17,000 B`, combined always-on `≤ 55,000 B`) and tail sentinels prevent silent rule truncation.
- **Upgrade isolation:** User-evolved memory, fault ledgers, watch state, and private overrides sit in git-ignored `overlay/`, so `git merge --ff-only` never collides with your files.

---

## Six Genuine Distinguishers

1. **Epistemic Verification for Non-Code Work:** Every factual claim cites a store read in the current session or carries `[inferred]`; every check states the Rival-Hypothesis Test; console procedures use negative-capable `Paste:` / `Record:` and blank `Observed:` fields.
2. **Empirical Fault-Counter Ledgers (`✗ / ✓`):** Each agent tracks live `✗ N× / ✓ M×` counts on its own recurring mistakes, proving which prose rules fail and belong in mechanical hooks.
3. **Rules as Experiments and Hard-Capped Memory:** Hard byte ceilings on the always-loaded surface (`MEMORY.md ≤ 17,000 B`, `AGENTS.md ≤ 15,000 B` core, `personality/*.md ≤ 8,000 B`, total always-on `≤ 55,000 B`) pair with a four-class compression test (*vestigial, derivable, duplicated, one-off*). Shared `memory/` never drops "derivable" rules so weaker readers still have them.
4. **Adversarial Cross-Vendor Peer Review and Anti-Authority-Laundering:** Bare agreement is a failed review (`VERIFIED` and `NOT VERIFIED` must both be populated); a relayed instruction from a peer agent is a claim, never an order.
5. **Sequential Naval Watch and Quota-Tripwire Relief:** One executive holds write authority at a time (`overlay/WATCH.md`; a hook refuses off-watch file edits to shared memory and law), guided by advisory `OK` / `WARN` / `PARK` / `RELIEVE NOW` tripwires that protect flat-rate consumer plans.
6. **Measured Cross-Harness Traps and `overlay/` Upgrade Hygiene:** Law, skills and memory load from the workspace, and nothing is written to `~/.claude/` or `~/.gemini/` (each harness still adds your own user layer; Chapter 0 §0.4), one canonical `skills/` source compiled to git-ignored `.claude/skills/` and `.agents/skills/`, and clean `git merge --ff-only` upgrades (*"Upstream never touches `overlay/`."*).

---

## Quickstart

On a Mac without Apple's Command Line Tools, the first `git` or `python3` command opens a dialog offering to install them. That is expected: click **Install**, wait for it to finish, then run the command again.

Install Claude Code first:

```bash
curl -fsSL https://claude.ai/install.sh | bash
```

If the installer says `~/.local/bin` is not on your `PATH`, that is expected too. Add it, then open a new Terminal tab:

```bash
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.zshrc
```

### Install `2mod1`

Download the current release from GitHub and set it up:

Run this from your home folder (`cd ~` first). Do not clone `2mod1` inside another project: `claude` loads `CLAUDE.md` from every folder above the one you start in, so a nested copy inherits that project's rules and your evaluation would not be of `2mod1` alone. `verify-install.py` warns if it finds one.

```bash
cd ~
git clone --branch v1.0.0 https://github.com/rxfelix99/2mod1.git
cd 2mod1
python3 scripts/setup-2mod1.py --mode 1mod --harness claude
python3 scripts/verify-install.py
```

Git prints a warning that the tag "is not a commit", then a long note that you are in "detached HEAD" state. Both are expected when you clone a release tag; nothing is wrong. To upgrade later, run `git pull --ff-only origin main`, then `python3 scripts/sync-skills.py` and `python3 scripts/verify-install.py`, inside `2mod1`; once a week a session start checks GitHub for a newer release and tells you (see [Chapter 2.6](docs/operations/02_installation_and_setup.md)).

**Guided mode.** Setup turns guided mode on in a new install: 2mod1 offers the next useful step (a pack, a skill, a page of the manual), explains each refusal, and teaches itself lesson by lesson. To start the first lesson, run the line setup prints (`claude "/guidance start"`, or `agy -i "/guidance start"` for Antigravity). Turn it off or back on at any time, and choose how much it says:

```bash
python3 scripts/guide-user.py level off
python3 scripts/guide-user.py level on
python3 scripts/guide-user.py help less    # also: more, some, auto
```

An install you upgrade with `git pull` stays off until you turn it on. See [Chapter 2.8](docs/operations/02_installation_and_setup.md).

For 2-model mode, also install the Antigravity CLI (`curl -fsSL https://antigravity.google/cli/install.sh | bash`), then:

```bash
python3 scripts/setup-2mod1.py --mode 2mod
python3 scripts/verify-install.py
```

Start a session from inside the `2mod1` directory:

```bash
cd 2mod1    # if you are not already there
claude
```

The first time, `claude` asks you to sign in: sign in with the Claude account you already have (Claude Pro or higher); `2mod1` has no subscription of its own. It then asks whether you trust this folder. Every earlier prompt can stay at its default, but this one cannot: the highlighted choice does not trust the folder, so move the selection to the trust option before you press Return. Claude Code remembers the answer, so the question comes only once per folder.

Ask the agent questions about `2mod1` itself: which files loaded, how many bytes remain in the budget, why a rule exists, and how `sample_onboarding` runs. See [Volume I, Chapter 5 — What Do I Do Next? Getting to Know `2mod1`](docs/operations/05_getting_to_know_2mod1.md).

Optional packs in [`packs/`](packs/) add domain tools (for example, `mac-posture` and `ics-travel`). Each installs into `overlay/`, so upgrades never touch it; see the pack's `README.md`.

---

## Two-Volume Manual Structure

Borland's Turbo C manuals split cleanly into Operations and Reference. This repository keeps the same two-volume layout:
- **[Volume I — Operations Manual](docs/operations/README.md):** What `2mod1` does, the Habitation Thesis, architecture, macOS setup, connecting `claude` and `agy`, `UC1`–`UC7` walkthroughs, and self-interrogation prompts.
- **[Volume II — Reference Manual](docs/reference/README.md):** Glossary, byte ceilings and writer authority, `2mod1.toml` keys, all 21 command-line interface (CLI) scripts, 9 canonical skills, overlay hook contracts, and version-pinned transcript schemas.

---

## Repository Layout

| Path | Role |
|---|---|
| `2mod1.toml` | Default workspace manifest (mode, agent names, caps, stores, hooks, versions) |
| `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` | Shared law and harness-specific workspace bootstraps |
| `.agents/rules/` | Modular law files (`roleplay_law.md` always-on; `*_law.md` on `model_decision`) |
| `skills/` | Canonical skill definitions compiled by `scripts/sync-skills.py` |
| `personality/` | Starter `Solon` and `Scipio` personality templates (`8,000 B` cap) |
| `memory/` | Starter epistemic memory bank (`MEMORY.md`, `INDEX_*.md`, topic records) |
| `projects/` | Git-native Markdown project store (`_README`, `_plan`, `_sbs`, `_log`) |
| `reviews/` | Shared read-only Executive Peer Review contract |
| `packs/` | Optional overlay packs (`ics-travel`, `mac-posture`), installed by copying into `overlay/` |
| `overlay.example/` | Generic zero-PII example overlay demonstrating `UC7` |
| `scripts/` | 21 verb-noun hyphenated Python 3.9+ stdlib CLI tools |
| `docs/operations/` | **Volume I — Operations Manual** (motivation, install, harnesses, `UC1`–`UC7`, next steps) |
| `docs/reference/` | **Volume II — Reference Manual** (glossary, rules, config, CLI, skills, hooks, pins) |
| `tests/` | Automated `pytest` / `unittest` suite and synthetic fixtures |

---

## License

`MIT` — Copyright (c) 2026 Robin Felix. See [LICENSE](LICENSE).
