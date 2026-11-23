<!-- DTG: 202611221742 -->
# Chapter 5 — What Do I Do Next? Getting to Know `2mod1`

> **Lay Down the Law.**

Once `setup-2mod1.py` and `verify-install.py` pass, **the best way to get to know `2mod1` is to open a session inside the repository and ask `2mod1` questions about itself.**

Because `AGENTS.md`, `.agents/rules/`, `skills/`, `memory/`, `docs/`, and the local SQLite FTS5 search index all live inside the workspace, `Solon` or `Scipio` can read its own constitution, inspect its live configuration, search its manuals, check its own byte caps, and explain every mechanism with `[measured]` citations from your actual tree.

---

## 5.1 A Six-Stage Self-Interrogation Playbook

Start `claude` or `agy` inside your `2mod1/` directory and work through these six conversations in order:

### Stage 1 — Inspect What Loaded on Startup
Ask your executive to prove its workspace isolation and byte budget:
> *"Tell me which governance, personality, watch, and memory files you loaded for this workspace. Report every `SENTINEL-*` token you see, run `python3 scripts/verify-install.py`, and tell me how many bytes remain in our always-on budget."*

**What you learn:** You see firsthand that nothing leaked from global dotfiles, how the `55,000 B` combined ceiling (and Antigravity's `24,000 B` expanded `GEMINI.md` limit) works, and which `overlay/` files are active.

### Stage 2 — Ask Why the Rules Exist
Ask the agent to read its own law and explain the design behind it:
> *"Read `AGENTS.md`, `.agents/rules/workflow_law.md`, and `docs/operations/00_what_2mod1_does_for_you.md`. Why is `Step N` banned, why must `Observed:` stay blank until I paste output, and why are 'derivable' rules never deleted from `overlay/memory/`?"*

**What you learn:** You learn the difference between plan sections (`§N`) and executable steps (`SN`), how epistemic verification catches ungrounded claims, and why shared memory stays explicit for weaker future readers.

### Stage 3 — Test Epistemic Verification Live
Ask a concrete question about your Mac and require `[measured]` vs. `[inferred]` discipline:
> *"Check what Python, Git, and SQLite versions are installed on this Mac and whether `overlay/2mod1.overlay.toml` is overriding `2mod1.toml`. Before running checks, state the Rival-Hypothesis Test for each check and mark your answer `[measured]` or `[inferred]`."*

**What you learn:** You see the agent refuse to guess from training data, retrieve live configuration from `2mod1.toml` / `overlay/2mod1.overlay.toml`, and separate measured facts from recall.

### Stage 4 — Walk Through `sample_onboarding` Together
Run your first governed project lifecycle step by step:
> *"Run `/open-project sample_onboarding`, explain the conformance output, present `S0` with its `Paste:` contract, and guide me through closing `S0` into the log."*

**What you learn:** You experience the `_README` → `_plan` → `_sbs` → `_log` loop and watch `close-project.py` refuse closure if log evidence, plan `✅`, or SBS removal is missing.

### Stage 5 — Watch Memory & the Fault Ledger Evolve
Teach the workspace one real preference or catch one agent slip, then inspect how it records it:
> *"Run `/remember-session` to store one operational convention we agreed on today in `overlay/memory/`, verify `check-memory-banks.py`, and show me your `✗ / ✓` fault ledger in `overlay/personality/`. At what failure count would a rule graduate to `scripts/check-hard-stops.py`?"*

**What you learn:** You see how `overlay/memory/` commits cleanly in its own Git repo without dirtying the outer `2mod1` skeleton, and how `✗ 3×` failures turn prose into code.

### Stage 6 — Explore `2mod` Peer Review & Your Own `overlay/`
If you have both harnesses (or want to preview `overlay.example/`):
> *"Search the FTS5 index via `scripts/index-store.py --search 'overlay'`, run a `--dry-run` `/peer-review` on `docs/operations/01_overview_and_architecture.md`, and sketch how I would connect my own project folder or custom scripts under `overlay/` without touching upstream files."*

**What you learn:** You see FTS5 search (`index-store.py`), read-only adversarial peer review (`peer-review.py`), and the five upgrade-safe seams (`2mod1.overlay.toml`, `OVERLAY_LAW.md`, `overlay/memory/`, `overlay/skills/`, and `[stores]`/`[hooks]`).

---

## 5.2 Tips for Daily Operation
- **Ask `2mod1` to search itself:** Whenever you forget a flag, error code, or cap, tell your agent to query `python3 scripts/index-store.py --search "<term>"` or inspect `docs/reference/`.
- **Read your agent's personality file occasionally:** Over weeks of work, `overlay/personality/exec_{a,b}.md` becomes an empirical mirror—showing not only which mistakes the model keeps making (`✗ N×`), but also the working habits you reinforce.
- **Keep upstream clean:** Never edit tracked core files when an `overlay/` hook can carry your rule. Run `git status --short` periodically to confirm your workspace upgrades with `git pull --ff-only`.
