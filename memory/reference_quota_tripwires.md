---
name: reference_quota_tripwires
description: "Consumer Pro subscription quota tripwire thresholds and 1mod vs 2mod state machine."
---
<!-- DTG: 202701010143 -->
# Quota Tripwires (`1mod` & `2mod`)

`scripts/check-quota.py` evaluates consumer Pro 5-hour and weekly quota readings and prints a `dtg=YYYYMMDDTTTT` stamp on both `--record` and `--status` so cached readings are never mistaken for live state:
- **`1mod` mode:** `OK` (`five_hour > 40` and `weekly_pace >= 1.0`), `WARN` (`five_hour > 30`), or `PARK` (`five_hour <= 30`). Never emits `RELIEVE NOW`.
- **`2mod` mode:** `OK` → `WARN` → `PARK` (if `reset_minutes <= 60` and `weekly_pace >= 1.0`) → `RELIEVE NOW` (only if peer has `weekly_pace >= 1.0` and `five_hour > 30`) → `PARK` (otherwise, never relieving into a scarce peer pool).
- **Unified Gemini pool:** Gemini models (`Helium`, `Hydrogen`, `Neon`, `Carbon`) share a unified `Gemini Models` 5-hour and weekly quota pool, drawn down by token cost (the CLI's `/usage` text says so). Use `Helium` by default. In one maintainer test (2026-12-31, one run per task on code and project review), `Carbon` drew about 12 times the 5-hour quota of `Hydrogen` at high effort with no better scores.
- **A weekly average hides 5-hour bursts:** test a change of model or effort against the busiest 5-hour windows, not the weekly mean. The usage gauge moves in whole points, so small runs cannot be ranked by it.
- **Record a baseline when you measure it:** Claude Code prunes transcripts after about 30 days, so token use recomputed later from transcripts reads far too low.
- **A window can refill before its printed reset** (seen once; cause unknown). Read the usage again before parking work to wait for a reset.
