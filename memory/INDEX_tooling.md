<!-- DTG: 202612111703 -->
# Tooling & Harness Index

*Hard cap: ≤ 24,000 B (`wc -c`); each entry bullet ≤ 400 B.*

## Harness & Quotas
- [Antigravity & Claude rule loading](reference_antigravity_rule_loading.md) — `scripts/verify-install.py`: 24,000 B per-file drop limit, ~20k-token (`≤ 3.18 B/tok`) always-on budget, optional `@` include behavior
- [Quota tripwires](reference_quota_tripwires.md) — `scripts/check-quota.py`: 1-model vs. 2-model Pro-tier quota state machine (`OK` / `WARN` / `PARK` / `RELIEVE NOW`) and unified `Gemini Models` pool
- [Shell, hook matcher, and safe-swap discipline](feedback_shell_and_hook_guards.md) — static `PreToolUse` matcher, `zsh` `=` trap, running-script check, `"x"` create, base-diff swaps, copied header DTGs, past-dated fixtures, no ssh `osascript`, no standalone rollback block, Claude Code hook output contract, zsh `read` prompts and `PATH` stubs in scripts
- [Credential hygiene](feedback_credential_hygiene.md) — config surveys print key names only; deny credential reads in settings and hard stops; verify tokens by a non-secret claim; report and rotate on exposure

## Personality Extraction
- [Fail-closed P1–P7 personality extraction](reference_personality_extraction_logic.md) — `scripts/extract-personality.py`: explicit-path transcript schemas (`claude 2.1.304`/`2.1.330`, `agy 1.5.11`/`1.5.14`), noise filtering, `8,000 B` cap
