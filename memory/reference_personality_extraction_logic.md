---
name: reference_personality_extraction_logic
description: "Fail-closed P1-P7 personality extraction logic and pinned transcript schemas for Claude Code and Antigravity."
---
<!-- DTG: 202611221738 -->
# Fail-Closed P1–P7 Personality Extraction

1. **P1 (Gather, Fail-Closed):** `scripts/extract-personality.py` reads **only** explicit `--transcript <path>` arguments or `[personality] transcript_paths` in `overlay/2mod1.overlay.toml`. Never globs `~/.claude/` or `~/.gemini/`.
2. **Claude Code (`2.1.304` / `2.1.330`):** Filters `type in ("user", "assistant")` with `isSidechain == false` and matching `cwd`; drops `api-request-blob`, `tool_result`, and `<system-reminder>` payloads.
3. **Antigravity (`1.5.11` / `1.5.14`):** Requires `--confirm-workspace` or `overlay/2mod1.overlay.toml` listing (JSONL lacks `workspace`); extracts `<USER_REQUEST>` from `USER_INPUT` and `content` from `PLANNER_RESPONSE`.
4. **P2–P7:** Extracts grounded traits (`>= 2` sightings), routes to the agent's own `overlay/personality/exec_{a,b}.md` (`≤ 8,000 B`), and runs `P6` load-check on installed harness(es).
