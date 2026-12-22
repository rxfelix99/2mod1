---
trigger: model_decision
description: "2mod1 shared law §IV-A-2, §X: Plan vs SBS structure (§N sections, SN steps), Paste:/Observed: contract, Run on:, Step Chaining, and Capture Ladder."
---
# 2mod1 shared law — §IV-A-2, §X: Plan, SBS & Capture Ladder (202612221426)

## IV-A-2. Plan and SBS Structure
* **Sections vs. Steps:** Plan sections use `§N`; executable steps use `SN` (`S0`, `S1`, `S2`, ...). Never use `"Step N"` and never renumber existing `SN` identifiers.
* **Three-Document Separation:**
  * `<slug>_plan.md`: Requirements, architecture, baselines, and unbolded Step Index lines (`- S0. ...` or `- S0: ...`, carrying `**Run on:**` model/effort; a closed step puts `✅` right after the separator, `- S0. ✅ Title`, where `audit-project.py` reads it; never bold `- **S0.**`).
  * `<slug>_sbs.md`: Sparse, unexecuted procedures only. Once a step is closed, remove it from SBS.
  * `<slug>_log.md`: Append-only execution evidence and dated `## YYYYMMDDTTTT · SN` level-2 closures, each with a `**Run by:**` line naming who ran the step and a fenced block of its output (`close-project.py` refuses a step without both).
* **The `Paste:` / `Observed:` Contract:**
  * Every console or verification step uses `BEFORE YOU RUN → DO → EXPECT → Paste: → Observed:` (field or off-computer steps substitute `Record:` for `Paste:`).
  * Inside `**Do:**` prose, avoid slash-containing tokens like `6/6` or `A/B` that automated link/path checkers can mistake for unresolved disk paths (`6 of 6`, `A-vs-B`).
  * Cautions precede the command they guard.
  * `Observed:` stays blank until real output is pasted or recorded. Never pre-fill `Observed:`.
  * **Negative-Capable Checks:** Every verification must specify what failure looks like (`Rival-Hypothesis Test`).
* **Step Chaining:** Up to 5 contiguous SBS steps may chain in one session before closing with `close-project.py`.

## X. Capture Ladder
* **Tier 1 (Capture):** Raw session notes, console pastes, and observations.
* **Tier 2 (Record):** Validated project logs, `memory_dir` topic records, and `overlay/personality/` updates.
* **Tier 3 (Model/Law):** Promoted governance rules (`AGENTS.md`, `.agents/rules/`, `docs/`).

Load sentinel (probe only; keep as the last line): SENTINEL-WORKFLOW-2mod1f06
