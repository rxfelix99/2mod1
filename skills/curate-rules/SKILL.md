---
name: curate-rules
description: "Audits AGENTS.md, bootstraps, and .agents/rules/ against physical byte caps and the four-class compression test, routing durable lessons to memory_dir."
harness: "both"
metadata:
  node_type: "skill"
  dtg: "202611180926"
  law: "AGENTS.md §I"
---
# Curate Rules

1. Measure byte sizes (`wc -c`) of `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.agents/rules/roleplay_law.md`, and `overlay/OVERLAY_LAW.md` via `python3 scripts/verify-install.py`.
2. Apply the four-class compression test (`vestigial`, `derivable`, `duplicated`, `one-off`) to any bloated section, naming the class for every removed line.
3. Move durable operational lessons out of bootstraps into `<memory_dir>` topic records and `INDEX_*.md`.
4. Bump `YYYYMMDDTTTT` DTG headers on modified files and re-run `python3 scripts/verify-install.py`.
