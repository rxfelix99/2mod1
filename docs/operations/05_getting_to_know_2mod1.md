<!-- DTG: 202612221426 -->
# Chapter 5 — What Do I Do Next? Getting to Know `2mod1`

> **Lay Down the Law.**

Once `setup-2mod1.py` and `verify-install.py` pass, open a session inside the `2mod1/` directory and ask `2mod1` questions about itself.

Because `AGENTS.md`, `.agents/rules/`, `skills/`, `memory/`, `docs/`, and the local SQLite Full-Text Search 5 (FTS5) index sit inside the workspace, `Solon` or `Scipio` can read its own constitution, inspect its live configuration, search its manuals, measure its byte budgets, and explain every mechanism from live files.

---

## 5.1 Six-Stage Self-Interrogation Playbook

Start `claude` or `agy` inside `2mod1/` and run these six prompts in order:

### Stage 1 — Startup Load and Byte Budget Inspection
Ask your executive to prove workspace isolation and byte headroom:
> *"Tell me which governance, personality, watch, and memory files you loaded for this workspace. Report every `SENTINEL-*` token you see, run `python3 scripts/verify-install.py`, and tell me how many bytes remain in our always-on budget."*

**Checks:** Isolation from global dotfiles, the `55,000 B` combined ceiling, Antigravity's `24,000 B` expanded `GEMINI.md` limit, and active `overlay/` files.

### Stage 2 — Law Rationale and Shared Memory Rules
Ask the agent to read its own law and state the reasons behind it:
> *"Read `AGENTS.md`, `.agents/rules/workflow_law.md`, and `docs/operations/00_what_2mod1_does_for_you.md`. Why is `Step N` banned, why must `Observed:` stay blank until I paste output, and why are 'derivable' rules never deleted from `overlay/memory/`?"*

**Checks:** Distinction between plan sections (`§N`) and executable steps (`SN`), blank `Observed:` discipline, and explicitness of shared memory for weaker readers.

### Stage 3 — Live Epistemic Verification Check
Ask a concrete question about your Mac and enforce `[measured]` vs. `[inferred]` labels:
> *"Check what Python, Git, and SQLite versions are installed on this Mac and whether `overlay/2mod1.overlay.toml` is overriding `2mod1.toml`. Before running checks, state the Rival-Hypothesis Test for each check and mark your answer `[measured]` or `[inferred]`."*

**Checks:** Refusal to guess from recall, live retrieval from `2mod1.toml` / `overlay/2mod1.overlay.toml`, and separation between measured values and inference.

### Stage 4 — Guided Project Walkthrough on `sample_onboarding`
Run a governed project lifecycle step by step:
> *"Run `/open-project sample_onboarding`, explain the conformance output, present `S0` with its `Paste:` contract, and guide me through closing `S0` into the log."*

**Checks:** The `_README` → `_plan` → `_sbs` → `_log` triad and `close-project.py` refusal when the step's log entry lacks its heading, a `**Run by:**` line or a non-empty fenced block of output, when the plan lacks `✅`, or when the step is still in the step-by-step (SBS) file. The script checks that evidence is present, not that it is true.

### Stage 5 — Memory Curation and Fault-Ledger Growth
Store one operational convention and inspect the fault ledger:
> *"Run `/remember-session` to store one operational convention we agreed on today in `overlay/memory/`, verify `check-memory-banks.py`, and show me your `✗ / ✓` fault ledger in `overlay/personality/`. At what failure count would a rule graduate to `scripts/check-hard-stops.py`?"*

**Checks:** Clean commits inside `overlay/memory/` with zero dirty files in the outer skeleton, plus the `✗ 3×` graduation rule from prose to hook.

### Stage 6 — FTS5 Search, Peer Review, and Overlay Seams
If you have both harnesses (or want to inspect `overlay.example/`):
> *"Search the FTS5 index via `scripts/index-store.py --search 'overlay'`, run a `--dry-run` `/peer-review` on `docs/operations/01_overview_and_architecture.md`, and sketch how I would connect my own project folder or custom scripts under `overlay/` without touching upstream files."*

**Checks:** FTS5 query output (`index-store.py`), read-only headless peer review (`peer-review.py`), and the five upgrade-safe seams (`2mod1.overlay.toml`, `OVERLAY_LAW.md`, `overlay/memory/`, `overlay/skills/`, and `[stores]`/`[hooks]`).

---

## 5.2 Daily Operating Habits
- **Query the local index:** When you forget a flag, exit code, or byte cap, tell the agent to run `python3 scripts/index-store.py --search "<term>"` or inspect `docs/reference/`.
- **Reread the personality ledger periodically:** Over weeks of use, `overlay/personality/exec_{a,b}.md` records which errors recur (`✗ N×`) and which habits hold (`✓ M×`).
- **Keep upstream clean:** Put local rules in `overlay/`, never in tracked skeleton files. Run `git status --short` before `git pull --ff-only`.
