<!-- DTG: 202611221742 -->
# 2mod1

> **Lay Down the Law.**
> *Epistemic verification, hard-capped memory, empirical fault ledgers, and watch-relief governance for Claude Code and Google Antigravity.*

`2mod1` is a standalone, workspace-scoped dual-executive AI governance skeleton for macOS—**two models, one law, one writer at a time.** It runs in a plain Git folder using stock macOS Python 3.9+ and SQLite FTS5, starts out of the box on a single \$20/month consumer subscription (**1-model mode**: Claude Pro via `claude` or Google AI Pro via `agy`), and scales to **2-model mode** (\$40/month combined) with sequential watch relief (`Solon` and `Scipio`) and adversarial cross-vendor peer review.

---

## What Will This Do for Me?

Software engineering agents rely on compilers and test suites to catch mistakes. Non-code work—systems administration, architecture, research, and technical writing—has no compiler. Left to default prompts, AI agents fabricate recalled facts, silently drop bloated instruction files, repeat mistakes despite stern prose rules, and overwrite each other's files.

`2mod1` puts an auditable operating structure around your AI assistant:
- **Grounds every claim:** Agents retrieve facts from your files and mark `[measured]` vs. `[inferred]`, state what a failing check looks like before running it, and leave `Observed:` blank until you paste real console output.
- **Counts and eliminates recurring mistakes:** Each executive tracks live `✗ N× / ✓ M×` fault counters in its workspace personality ledger (`≤ 8,000 B`); repeated prose failures (`✗ 3×`) graduate into mechanical pre-tool hooks.
- **Fits inside real harness limits:** Hard byte ceilings (`AGENTS.md ≤ 15,000 B`, bootstraps `≤ 5,000 B`, `MEMORY.md ≤ 17,000 B`, combined always-on `≤ 55,000 B`) and tail sentinels prevent silent rule truncation.
- **Keeps upgrades clean:** All user-evolved memory, fault ledgers, watch state, and private overrides live in git-ignored `overlay/`, so upstream `git merge --ff-only` never collides with your data.

---

## Six Genuine Distinguishers

1. **Epistemic Verification for Non-Code Work:** Every factual claim cites a store read in-session or is marked `[inferred]`; every check answers the Rival-Hypothesis Test; console steps use Negative-Capable `Paste:` / `Record:` and blank `Observed:` contracts.
2. **Empirical Fault-Counter Ledgers (`✗ / ✓`):** Each agent tracks live `✗ N× / ✓ M×` counts on its own recurring failure modes, proving which prose rules keep failing and should become mechanical hooks.
3. **Rules as Experiments & Hard-Capped Memory:** Hard physical byte caps on the always-on surface (`MEMORY.md` ≤ `17,000 B`, `AGENTS.md` ≤ `15,000 B` core, `personality/*.md` ≤ `8,000 B`, total always-on ≤ `55,000 B`) plus a four-class compression test (*vestigial, derivable, duplicated, one-off*)—with shared `memory/` never pruned as "derivable."
4. **Adversarial Cross-Vendor Peer Review & Anti-Authority-Laundering:** Bare agreement is a failed review (`VERIFIED` and `NOT VERIFIED` must both be populated); relayed authority from a peer agent is a claim, not an order.
5. **Sequential Naval Watch & Quota-Tripwire Relief:** One writer on watch at a time (`overlay/WATCH.md`), with `OK` / `WARN` / `PARK` / `RELIEVE NOW` advisory quota tripwires preserving flat-rate Pro subscriptions.
6. **Empirical Cross-Harness Traps & `overlay/` Upgrade Hygiene:** Workspace-only loading (never touching `~/.claude/` or `~/.gemini/`), canonical `skills/` compilation to git-ignored `.claude/skills/` and `.agents/skills/`, and clean `git merge --ff-only` upgrades (*"Upstream never touches `overlay/`"*).

---

## Quickstart

```bash
git clone https://github.com/rxfelix/2mod1.git
cd 2mod1
python3 scripts/setup-2mod1.py --mode 1mod --harness claude
python3 scripts/verify-install.py
```

For 2-model mode (both `claude` and `agy` installed):

```bash
python3 scripts/setup-2mod1.py --mode 2mod
python3 scripts/verify-install.py
```

**What to do next:** Start a session inside the `2mod1` folder and ask your agent questions about `2mod1` itself—what it loaded, why its rules work the way they do, and how to walk through `sample_onboarding`. See [Volume I, Chapter 5 — Getting to Know `2mod1`](docs/operations/05_getting_to_know_2mod1.md).

---

## Documentation (Turbo C Two-Volume Manual)

- **[Volume I — Operations Manual](docs/operations/README.md):** What `2mod1` does for you, the Habitation Thesis, architecture, macOS setup, connecting `claude` and `agy`, `UC1`–`UC7` walkthroughs, and self-interrogation guide.
- **[Volume II — Reference Manual](docs/reference/README.md):** Complete glossary, byte caps and writer authority, `2mod1.toml` keys, all 17 CLI scripts, 8 canonical skills, overlay hook contracts, and version-pinned transcript schemas.

---

## Repository Map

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
| `overlay.example/` | Generic zero-PII example overlay demonstrating `UC7` |
| `scripts/` | 17 verb-noun hyphenated Python 3.9+ stdlib CLI tools |
| `docs/operations/` | **Volume I — Operations Manual** (motivation, install, harnesses, `UC1`–`UC7`, next steps) |
| `docs/reference/` | **Volume II — Reference Manual** (glossary, rules, config, CLI, skills, hooks, pins) |
| `tests/` | Automated `pytest` / `unittest` suite and synthetic fixtures |

---

## License

`MIT` — Copyright (c) 2026 Robin Felix. See [LICENSE](LICENSE).
