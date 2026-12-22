---
name: open-project
description: "Opens a project in the configured project store, runs currency and template checks, reconciles hand-executed SBS rows, and returns a structured verdict."
harness: "both"
metadata:
  node_type: "skill"
  dtg: "202612221429"
  law: "AGENTS.md §IV-A, §IV-A-2"
---
# Open Project

1. Read `.agents/rules/projects_law.md` and `.agents/rules/workflow_law.md`.
2. Run `python3 scripts/open-project.py <slug>`.
3. Read `_README_<slug>.md`, `<slug>_plan.md`, `<slug>_sbs.md`, and `<slug>_log.md` from the active `projects_dir`.
4. If any SBS step has a non-blank `Observed:` line (`EXECUTED_IN_SBS`), propose reconciling it to the log and plan index before proceeding.
5. Return a two-line verdict first (`OPEN — ready`, `OPEN — with findings`, `ARCHIVED`, `ARCHIVED — with findings` or `NEEDS REPAIR`), naming the next `SN`, its title, and `**Run on:**` recommendation; for `ARCHIVED` name no step, and for `ARCHIVED — with findings` list the findings and offer `close-project.py <slug> --archive` to complete the format.
