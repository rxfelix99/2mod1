---
name: reference_antigravity_rule_loading
description: "Measured Antigravity and Claude Code always-on rule loading caps and optional @include behavior."
---
<!-- DTG: 202611221738 -->
# Antigravity & Claude Code Rule Loading

- **Antigravity (`agy`):** Silently drops any single rule file exceeding `24,000 B` (`wc -c`)—including `GEMINI.md` together with its `@[...]` inlined includes—and drops files when the always-on set exceeds the ~20,000-token budget. Dense governance text runs `≤ 3.18 B/token`, so keep `always_on_max_bytes = 55,000 B` and `GEMINI.md + exec_a.md + WATCH.md + OVERLAY_LAW.md ≤ 24,000 B`.
- **Optional `@` Includes:** Both `claude` (`@path`) and `agy` (`@[label](path)`) silently skip an absent target and load the rest of the bootstrap.
- **Verification:** Always run `python3 scripts/verify-install.py` after editing governance or overlay files to verify byte caps and tail sentinels.
