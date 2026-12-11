---
name: close-project
description: "Closes a completed SBS step or project session by verifying log evidence, updating the plan step index, removing the closed step from SBS, and auditing currency."
harness: "both"
metadata:
  node_type: "skill"
  dtg: "202612111503"
  law: "AGENTS.md §IV-A, §IV-A-2"
---
# Close Project

1. Read `.agents/rules/projects_law.md` and `.agents/rules/workflow_law.md`.
2. Verify `<slug>_log.md` contains a dated entry for step `SN` with `[measured]` evidence.
3. Mark `SN` `✅` in `<slug>_plan.md` Step Index, right after the separator (`- SN. ✅ Title`), remove `SN` from `<slug>_sbs.md`, and bump `<!-- DTG: YYYYMMDDTTTT -->` headers.
4. Run `python3 scripts/close-project.py <slug> --step <SN>` and confirm exit code `0`.
5. If closing the final step, run the Canonical Archiving Sequence (Rule 11 durable facts → `::archive` tag/banner → `audit-project.py <slug>`).
