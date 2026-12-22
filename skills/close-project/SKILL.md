---
name: close-project
description: "Closes a completed SBS step or project session by verifying log evidence, updating the plan step index, removing the closed step from SBS, and auditing currency."
harness: "both"
metadata:
  node_type: "skill"
  dtg: "202612221426"
  law: "AGENTS.md §IV-A, §IV-A-2"
---
# Close Project

1. Read `.agents/rules/projects_law.md` and `.agents/rules/workflow_law.md`.
2. Verify `<slug>_log.md` holds a `## YYYYMMDDTTTT · SN ✅` entry with a `**Run by:** <who ran it>` line and a fenced block of the step's `[measured]` output as printed; `close-project.py` refuses the step without both.
3. Mark `SN` `✅` in `<slug>_plan.md` Step Index, right after the separator (`- SN. ✅ Title`), remove `SN` from `<slug>_sbs.md`, and bump `<!-- DTG: YYYYMMDDTTTT -->` headers.
4. Run `python3 scripts/close-project.py <slug> --step <SN>` and confirm exit code `0` (`LOG_RUN_BY_MISSING` or `LOG_EVIDENCE_MISSING` means the log entry is incomplete).
5. If closing the final step, land the durable facts (Rule 11), then run `python3 scripts/close-project.py <slug> --archive --rule11 "<where they landed>"` and confirm `ARCHIVE_OK`. It writes the banner, lifecycle, status lines and log entry; never write them by hand.
