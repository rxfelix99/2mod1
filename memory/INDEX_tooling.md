<!-- DTG: 202701010143 -->
# Tooling & Harness Index

*Hard cap: ≤ 24,000 B (`wc -c`); each entry bullet ≤ 400 B.*

## Harness & Quotas
- [Antigravity & Claude rule loading](reference_antigravity_rule_loading.md) — `scripts/verify-install.py`: 24,000 B per-file drop limit, ~20k-token (`≤ 3.18 B/tok`) always-on budget, optional `@` include behavior
- [Quota tripwires](reference_quota_tripwires.md) — `scripts/check-quota.py`: 1-model vs. 2-model Pro-tier quota state machine (`OK` / `WARN` / `PARK` / `RELIEVE NOW`) and unified `Gemini Models` pool
- [Shell, hook, and shared-tree discipline](feedback_shell_and_hook_guards.md) — `PreToolUse` matcher, `zsh` traps, safe swaps, copied DTGs, shared-tree commits and stale writes, hook display channels, unquoted heredoc backticks, signal tests, state checks behind guards, handed-over commands
- [Moving a folder](feedback_moving_a_folder.md) — census symlink targets, sibling names, app databases and local-scope plugins, not only text; keep the migration tool out of its own list; run every write twice
- [Removing files](feedback_removing_files.md) — search callers by every member name, module stem and path; a hit in an output folder can prove recent use; prove git tracks it; a backup counts after a proved restore
- [Scripts that fail quietly](feedback_scripts_that_fail_quietly.md) — failures `set -e` misses, cleanup traps on read-only folders, launchd in a OneDrive folder (no listing, silent globs)
- [Credential hygiene](feedback_credential_hygiene.md) — config surveys print key names only; deny credential reads in settings and hard stops; verify tokens by a non-secret claim; report and rotate on exposure; print names before values
- [Leak-gate `@allow` exemptions](reference_leak_gate_exemptions.md) — `scripts/check-leak-scrub.py`: folder-scoped clauses, pathless hits never excused, other `@allow` forms fail closed (exit 2), history read as bytes
- [Skill splits: count the reads](feedback_skill_split_coverage.md) — a must-read reference moves bytes, not removes them; line-by-line coverage check of the old body before review

## Personality Extraction
- [Fail-closed P1–P7 personality extraction](reference_personality_extraction_logic.md) — `scripts/extract-personality.py`: explicit-path transcript schemas (`claude 2.1.304`/`2.1.330`, `agy 1.5.11`/`1.5.14`), noise filtering, `8,000 B` cap
