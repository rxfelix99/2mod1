<!-- DTG: 202611180927 -->
# Tooling & Harness Index

*Hard cap: ≤ 24,000 B (`wc -c`); each entry bullet ≤ 400 B.*

## Harness & Quotas
- [Antigravity & Claude rule loading](reference_antigravity_rule_loading.md) — 24,000 B per-file drop limit, ~20k-token always-on budget, optional `@` include behavior
- [Quota tripwires](reference_quota_tripwires.md) — 1-model vs. 2-model Pro-tier quota state machine (`OK` / `WARN` / `PARK` / `RELIEVE NOW`)

## Personality Extraction
- [Fail-closed P1–P7 personality extraction](reference_personality_extraction_logic.md) — explicit-path transcript schemas (`claude 2.1.304`, `agy 1.5.11`), noise filtering, `8,000 B` cap
