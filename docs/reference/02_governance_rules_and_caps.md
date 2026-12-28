<!-- DTG: 202612281353 -->
# Section 2 — Governance Rules, Writer Authority, and Byte Caps

## 2.1 Shared Law Structure
Global `§` numbers stay fixed across all six modular files:

| Section | Topic | File | Loading |
|---|---|---|---|
| `§I`, `§II` | Identity, Watch, Compression Test, Epistemic Data Access | `AGENTS.md` | Always-on |
| `§V`, `§VI`, `§VI-A` | Architecture, Tags, Naming, DTG Headers | `AGENTS.md` | Always-on |
| `§XIII` | Roleplay and Anti-Sycophancy Override | `.agents/rules/roleplay_law.md` | Always-on |
| `§IV-A`, `§IV-A-1` | Projects, Rule 11, and Artifact Storage | `.agents/rules/projects_law.md` | `model_decision` |
| `§IV-A-2`, `§X` | Plan/SBS Contract and Capture Ladder | `.agents/rules/workflow_law.md` | `model_decision` |
| `§VII`–`§IX` | Digests, Version Pins, Documentation Policy | `.agents/rules/output_versions_law.md` | `model_decision` |
| `§XIV` | Delegation, Off-Watch Stage-and-Verify, and Peer Review | `.agents/rules/delegation_law.md` | `model_decision` |

## 2.2 Physical Byte Caps (`wc -c`) and Byte Pair Encoding (BPE) Density
Dense governance text measures `≤ 3.18 B/token`. Keeping combined always-on files below `55,000 B` preserves headroom inside Antigravity's `~20,000`-token ceiling and `24,000 B` expanded-file limit:

| File / Surface | Cap (Bytes) | Rationale |
|---|---|---|
| `AGENTS.md` | `15,000` | Leaves headroom for `overlay/OVERLAY_LAW.md` |
| `CLAUDE.md` / `GEMINI.md` | `5,000` | Keeps harness bootstraps minimal |
| `.agents/rules/roleplay_law.md` | `5,000` | Always-on in both harnesses |
| `overlay/OVERLAY_LAW.md` | `10,500` | Keeps expanded `GEMINI.md` + includes (`5,000 + 8,000 + 500 + 10,500`) `≤ 24,000 B` |
| `overlay/personality/exec_{a,b}.md` | `8,000` | Single-slot cap per agent (`✗ / ✓` ledger + working notes) |
| `overlay/WATCH.md` | `500` | Single watch marker + sentinel |
| **Combined Always-On Ceiling** | **`55,000`** | Worst-case cap sum = `44,000 B` (~13.8k–20k tokens) |
| `MEMORY.md` | `17,000` | Router cap |
| `INDEX_*.md` | `24,000` | Per-index cap (`400 B` per bullet; prefix only `🆕`, `🛑`, `⚠️`) |

**Measured `agy` include-expansion trap (`S3`):** When `GEMINI.md` plus `@[...]` inlined includes reached `27,795 B` (`> 24,000 B`), `agy 1.5.11` dropped `OVERLAY_LAW.md` and the tail of `GEMINI.md` silently; at `21,996 B ≤ 24,000 B`, `6/6` sentinels loaded. `verify-install.py` checks `AGY_EXPANDED_CAP_EXCEEDED` explicitly.

## 2.3 Writer Authority Matrix (`AGENTS.md` §I)
| Store / Surface | `1mod` Writer | `2mod` Writer | Conditions |
|---|---|---|---|
| `AGENTS.md`, `.agents/rules/*`, `overlay/OVERLAY_LAW.md` | Active exec | On-watch exec | Captain approval + DTG bump (H1 `YYYYMMDDTTTT`, or the header comment in `OVERLAY_LAW.md`); off-watch file-tool writes refused as in the `memory_dir` row |
| `overlay/personality/exec_{a,b}.md` | Own agent | Own agent (on or off watch) | `≤ 8,000 B`; fail-closed `P1`–`P7` opt-in only |
| `memory_dir` (`overlay/memory/`) | Active exec | On-watch exec (or Captain seed grant) | Own Git repo; stage by name; `<agent>: ` commit prefix; an off-watch file-tool write is refused by `check-hard-stops.py` (`block_off_watch_writes`), a seed grant included: stage in `tmp/<job>/` for the on-watch exec to apply. Shell writes and commits are not hook-checked |
| `projects_dir` (`overlay/projects/`) | Active exec | On-watch exec | `_README`/`_plan`/`_sbs`/`_log` triad; never renumber `SN`; the watch is not hook-checked here |

## 2.4 Header Date-Time Group (DTG) Invariant (`AGENTS.md` §VI-A)
Run `date +%Y%m%d%H%M` before writing any stamp:
- **Scripts (`.py`, `.sh`):** `# DTG: YYYYMMDDhhmm | STATUS: CURRENT` on line 2 (under `#!`) or line 1.
- **Markdown (`.md`):** `<!-- DTG: YYYYMMDDhhmm -->` on line 1 (or after YAML frontmatter).
- **Governance (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.agents/rules/*.md`):** `(YYYYMMDDTTTT)` at the end of H1.
- **Skills (`SKILL.md`):** `metadata.dtg: "YYYYMMDDhhmm"`.

The `PreToolUse` hook enforces the first rule: a net-new header stamp that matches no `date +%Y%m%d%H%M` reading this session is denied (`trace_header_dtg`). Copy the reading; never type an "about now" stamp. The future-stamp guard reads data too, so test fixtures carry past dates and tests pin "now" with a flag instead of reading the clock.

## 2.5 Memory Record Shape
A memory record over 20,000 B opens with a `## Current` block of at most 3,000 B as its first heading: what is true now. Dated history sits below it under its own heading. A reader that stops after the first block still gets the current rule. `check-memory-banks.py` warns (never fails) on records that break this.

## 2.6 Credential Handling
- Keep tokens out of files an agent reads. Harness config that must hold one (an MCP server entry, for example) is mode `600`, and its path goes in `[hard_stops].protected_read_paths` and in `.claude/settings.json` `permissions.deny`.
- A script that surveys configuration prints key names, types and value lengths, never values. Redact by pattern (`token`, `key`, `secret`, `password`, `Authorization`, `Bearer`), not by file name.
- Verify a token by a non-secret claim (owner, issue date), never by printing it.
- If a secret reaches a transcript anyway, say so to the user at once, name the credential and where it went, and rotate it. Never quote it again.
- Allow rules stay narrow: no bare-interpreter or wildcard-install allow rules; destructive or outward-facing MCP tools stay under `ask`.
