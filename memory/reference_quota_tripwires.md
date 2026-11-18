---
name: reference_quota_tripwires
description: "Consumer Pro subscription quota tripwire thresholds and 1mod vs 2mod state machine."
---
<!-- DTG: 202611180927 -->
# Quota Tripwires (`1mod` & `2mod`)

`scripts/check-quota.py` evaluates consumer Pro 5-hour and weekly quota readings:
- **`1mod` mode:** `OK` (`five_hour > 40` and `weekly_pace >= 1.0`), `WARN` (`five_hour > 30`), or `PARK` (`five_hour <= 30`). Never emits `RELIEVE NOW`.
- **`2mod` mode:** `OK` → `WARN` → `PARK` (if `reset_minutes <= 60` and `weekly_pace >= 1.0`) → `RELIEVE NOW` (only if peer has `weekly_pace >= 1.0` and `five_hour > 30`) → `PARK` (otherwise, never relieving into a scarce peer pool).
