<!-- DTG: 202701010159 -->
# Section 7 — Version Pins, Transcript Schemas, and Clean-VM Baseline

## 7.1 Pinned Tool Versions (`2mod1.toml` `[versions]`)
- **Claude Code CLI (`claude`):** `2.1.352` (maintainer-tested; see 7.5; the clean VM for this release installed `2.1.358`, which was not put through the 7.5 checks) (`2.1.347` on the previous clean-VM fresh install; `2.1.345` for `v0.7.x`; `2.1.332` verified in `S3.1`; `2.1.304` baseline schema)
- **Google Antigravity CLI (`agy`):** `1.6.7` (installed by the `v0.13.0` clean-VM test; the 7.5 checks were last run on `1.6.1`) (`1.6.5` for `v0.12.1` and `v0.12.2`; `1.6.4` for `v0.12.0`; `1.6.2` for `v0.11.0`; `1.6.1` for `v0.10.x`; `1.6.0` for `v0.9.x`; `1.5.30` on the clean-VM fresh install; `1.5.29` for `v0.7.x`; `1.5.24` for `v0.3.0`; `1.5.17` verified in `S3.1`; `1.5.11` baseline schema)
- **Git:** `2.54.0` (Xcode Command Line Tools (CLT))
- **Python:** `3.9+` (verified on stock macOS `3.9.6` and Homebrew `3.15.1`)
- **SQLite:** `3.35+` with Full-Text Search 5 (`fts5`) enabled (`3.54.0` verified)

## 7.2 Headless Peer-Review Invocation
- **Claude Code (`exec_b`):** `claude -p --model <model> --tools "" --permission-mode plan "<prompt>"`
- **Antigravity (`exec_a`):** `agy --mode plan --settings '<deny list>' --model <model> -p "<prompt>"` *(flags first, `-p` last; the deny list refuses every tool namespace, MCP included; defaults to `gemini-helium-high` via `agents.exec_a_peer_review_model`)*

## 7.3 Pinned `P1`–`P7` Transcript Schemas (`scripts/extract-personality.py`)
- **Claude Code (`2.1.304` / `2.1.330` / `2.1.347` / `2.1.352`):** JSON Lines (JSONL) with `type` (`user`, `assistant`, `api-request-blob`, `api-request`, `api-request-shape`, `attachment`, `queue-operation`, `file-history-snapshot`, `last-prompt`, `ai-title`, `cost-state`, `atis-latch`, and from `2.1.347` `api-request-route`, `data-flow-records`, `tools-used`), `cwd`, `isSidechain`, `promptSource`/`turnOrigin`, `message.content`. Extractor keeps `user`/`assistant` where `isSidechain == false`, `cwd` matches workspace, and `isMeta`/`sourceToolUseID`/`toolUseResult` are absent; drops `api-request-blob`, `tool_result`, and `<system-reminder>` blocks.
- **Antigravity (`1.5.11` / `1.5.14`):** JSONL (`transcript_full.jsonl`) with `step_index`, `source` (`USER_EXPLICIT`, `MODEL`), `type` (`USER_INPUT`, `PLANNER_RESPONSE`), `content`. **No `workspace` field exists in JSONL**; extractor fails closed (`rc=2`) unless the path is listed in `[personality] transcript_paths` or `--confirm-workspace <name>` is passed. Unknown schemas fail closed (`rc=3`).

## 7.4 Clean-VM Verification Baseline (`S3.1`)
Verified inside a clean Tart `2.42.0` `macos-golden-gate-vanilla:latest` virtual machine (VM) (`macOS 27.2` Build `26B123`, `100 GB` disk) with Gatekeeper restored (`spctl --global-enable`), standard passworded `sudo`, no Homebrew, and no pre-existing `~/.claude` or `~/.gemini`:
- **Always-on totals (`2mod`):** `12,186 B` (`claude`) / `12,405 B` (`agy`) vs. `55,000 B` ceiling.
- **Sentinel probes:** `5/5` expected sentinels in `claude -p`; `6/6` in `agy --mode plan -p`.
- **Workspace isolation (`/context`):** `6` workspace memory files (`5.3k` tokens) and `38` skills (`8` workspace + Claude Code built-ins, `6.1k` tokens), zero personal host files.

**Current release (`v1.0.0`, 2027-01-01):** tested in a clean VM of `macOS 27.3` (Build `26C62`) with `claude 2.1.358` and `agy 1.6.7` installed. `setup-2mod1.py` and `verify-install.py` exit `0` in `1mod` and `2mod` mode, `git status --short` is empty, and no test fails: of 608 core tests, 606 pass and 2 are skipped (they need Python 3.11), and all 169 pack tests pass. An upgrade from `v0.13.0` with the steps in [Chapter 2.6](../operations/02_installation_and_setup.md) passes `verify-install.py` and stays at the `standard` level. A signed-in `claude` session opened the first lesson with no refusal. `agy` was not signed in for this run; its guided sessions were tested in a signed-in VM on the builds before the release. The sentinel and `/context` figures above were not re-measured.

## 7.5 Who Tests a New Tool Version
You never test a new `claude` or `agy` release for `2mod1`; the maintainers do, and ship the result in a `2mod1` update (`git pull --ff-only origin main`, then the two commands in [Chapter 2.6](../operations/02_installation_and_setup.md)). The pins above name the versions we tested. If your installed version is newer than a pin, nothing is wrong: update `2mod1` when the next release lands.

`agy 1.6.0`, checked by the maintainers on 2026-12-17: `agy --mode plan -p` loads all six sentinels in a `2mod1` workspace; the `--settings` deny list in `scripts/peer-review.py` refuses a file read that the same call without it performs (control run); the peer-review model `gemini-4-hydrogen-high` resolves. Not yet re-measured on `1.6.0`: the live `agy` hook contract and the `P1`–`P7` transcript schema; their unit tests pass against fixtures from earlier versions.

`agy 1.6.1`, checked by the maintainers on 2026-12-18: all six sentinels load under `agy --mode plan -p`; a `PreInvocation` hook's plain text does not reach the model, while the `injectSteps` document that `scripts/run-hook.py` now prints does (the model quoted the injected date line, and answered NONE with the previous `run-hook.py`); the `--settings` deny list in `scripts/peer-review.py` refuses a file read that the same call without it performs (control run). Not yet re-measured on `1.6.1`: the `P1`–`P7` transcript schema.

`claude 2.1.352`, checked by the maintainers on 2026-12-17 in a clean throwaway VM, side by side with `2.1.347` (same battery, same workspace, both binaries run by path with auto-update off): both loaded all six sentinels under `claude -p --tools "" --permission-mode plan`; both ran an allowed Bash call and refused the banned-pattern call and a write to `overlay/WATCH.md` through the `PreToolUse` hook; both delivered the `SessionStart` lines (watch status and the update notice) to the model; a `--tools ""` reviewer ran no command. No difference between the two versions. The same run found a defect that predates `2.1.352`: both versions write `api-request-route`, `data-flow-records` and `tools-used` transcript records that `extract-personality.py` rejected as `SCHEMA_MISMATCH` (every transcript failed closed); they are now skipped, and a genuinely unknown record type still fails closed. Not measured: a `claude` interactive session, and the headless `claude` peer reviewer end to end (`peer-review.py` against a real `claude` review).
