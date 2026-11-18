---
trigger: model_decision
description: "2mod1 shared law §VII, §VIII, §IX: Status digest format, version-pinned tool registry, and documentation lookup policy."
---
# 2mod1 shared law — §VII, §VIII, §IX: Output, Versions & Docs Policy (202611180925)

## VII. Output & Status Digests
* File status digests only on Captain direction, carrying a `YYYYMMDDTTTT` DTG header, `[measured]` vs. `[inferred]` tags, and objective sign-off (`Solon` or `Scipio`).

## VIII. Tool Versions Registry
* Pinned tool versions live in `2mod1.toml` `[versions]` and `docs/reference/07_version_pins_and_schemas.md`.
* Verify the live CLI version (`claude --version`, `agy --version`, `python3 --version`) before asserting compatibility or writing version-bound flags/parsers.

## IX. Documentation Policy
* Before writing code or recommendations against a versioned tool or API, check the pinned version's official docs or local `--help` output rather than relying on model memory.

Load sentinel (probe only; keep as the last line): SENTINEL-OUTPUT_VERSIONS-2mod1g07
