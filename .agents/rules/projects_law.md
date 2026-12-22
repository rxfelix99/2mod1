---
trigger: model_decision
description: "2mod1 shared law §IV-A, §IV-A-1: Project store contract, open-project.py, Rule 10 currency audit, Rule 11 durable facts, and archiving sequence."
---
# 2mod1 shared law — §IV-A, §IV-A-1: Projects & Artifact Storage (202612221429)

## IV-A. Projects: Configured Project Store Contract
1. **Single Authoritative Store:** Projects live in the configured project store (`projects_dir` in `2mod1.toml` / `overlay/2mod1.overlay.toml`, or `[stores]` custom command hooks when `project_store = "custom"`). Never maintain a shadow copy.
2. **Opening a Project:** Always run `python3 scripts/open-project.py <slug>` first. It verifies template conformance (`_README_<slug>.md` with a one-line `**Goal:**` summary, `<slug>_plan.md` with unbolded `- SN.` / `- SN:` index lines, `<slug>_sbs.md`, `<slug>_log.md` with `## SN` level-2 headings), DTG headers, local wikilinks, plan-index ↔ SBS `SN` agreement, `Paste:`/`Record:`/`Observed:` contracts, and `Run on:` lines. Optional line-2 `<!-- ROLE: shared | agent -->` marks self-executed SBS files.
3. **Lifecycle Tags:** `::current`, `::on-deck`, `::on-hold`, `::archive` alongside `::project`.
4. **Precursor Gates:** A `precursors` row names the specific step or capability required (e.g., `#other_proj S4 ✅`), not just a project name.
5. **Rule 10 — Currency Audit:** Compare project claims against live files, configs, and memory before executing a step.
6. **Rule 11 — Land Durable Facts Before Archiving:** Facts true beyond a project's life must land in `memory_dir` or documentation before tagging `::archive`.
7. **Canonical Archiving Sequence:**
   - Land durable facts (Rule 11).
   - Run `python3 scripts/close-project.py <slug> --archive --rule11 "<where the durable facts landed>"`. It refuses, changing nothing, unless every plan step is `✅` and has a log entry, the SBS holds no step, each of README, plan and SBS has a `# ` title, the README has a lifecycle row and `audit-project.py` finds nothing else. It then writes the `> **ARCHIVED YYYY-MM-DD**` banner and `::archive` lifecycle and status rows in `_README_<slug>.md`, a `**Status:** ::archive — archived YYYY-MM-DD.` line in plan & SBS, and a `## YYYYMMDDTTTT — Project Archived` entry in `<slug>_log.md`, all four files or none, then verifies them and restores the originals if the verdict is not `ARCHIVED`. Never hand-write these lines: rerunning it completes a project archived only in part.
   - `audit-project.py` and `open-project.py` then report `ARCHIVED`; a project half-archived by hand reports `ARCHIVED — with findings`.

## IV-A-1. Artifact Storage
* Keep generated scratch artifacts in `tmp/` (git-ignored). Long-term artifacts live in the configured knowledge store (`docs/`, `memory_dir`, or overlay store).

Load sentinel (probe only; keep as the last line): SENTINEL-PROJECTS-2mod1e05
