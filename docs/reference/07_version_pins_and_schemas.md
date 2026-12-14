<!-- DTG: 202612141434 -->
# Section 7 — Version Pins, Transcript Schemas, and Clean-VM Baseline

## 7.1 Pinned Tool Versions (`2mod1.toml` `[versions]`)
- **Claude Code CLI (`claude`):** `2.1.347` on a clean-VM fresh install (`2.1.345` for `v0.7.x`; `2.1.332` verified in `S3.1`; `2.1.304` baseline schema)
- **Google Antigravity CLI (`agy`):** `1.5.30` on a clean-VM fresh install (`1.5.29` for `v0.7.x`; `1.5.24` for `v0.3.0`; `1.5.17` verified in `S3.1`; `1.5.11` baseline schema)
- **Git:** `2.54.0` (Xcode Command Line Tools (CLT))
- **Python:** `3.9+` (verified on stock macOS `3.9.6` and Homebrew `3.15.1`)
- **SQLite:** `3.35+` with Full-Text Search 5 (`fts5`) enabled (`3.54.0` verified)

## 7.2 Headless Peer-Review Invocation
- **Claude Code (`exec_b`):** `claude -p --model <model> --tools "" --permission-mode plan "<prompt>"`
- **Antigravity (`exec_a`):** `agy --mode plan --settings '<deny list>' --model <model> -p "<prompt>"` *(flags first, `-p` last; the deny list refuses every tool namespace, MCP included; defaults to `gemini-4-hydrogen-high` via `agents.exec_a_peer_review_model`)*

## 7.3 Pinned `P1`–`P7` Transcript Schemas (`scripts/extract-personality.py`)
- **Claude Code (`2.1.304` / `2.1.330`):** JSON Lines (JSONL) with `type` (`user`, `assistant`, `api-request-blob`, `api-request`, `api-request-shape`, `attachment`, `queue-operation`, `file-history-snapshot`, `last-prompt`, `ai-title`, `cost-state`, `atis-latch`), `cwd`, `isSidechain`, `promptSource`/`turnOrigin`, `message.content`. Extractor keeps `user`/`assistant` where `isSidechain == false`, `cwd` matches workspace, and `isMeta`/`sourceToolUseID`/`toolUseResult` are absent; drops `api-request-blob`, `tool_result`, and `<system-reminder>` blocks.
- **Antigravity (`1.5.11` / `1.5.14`):** JSONL (`transcript_full.jsonl`) with `step_index`, `source` (`USER_EXPLICIT`, `MODEL`), `type` (`USER_INPUT`, `PLANNER_RESPONSE`), `content`. **No `workspace` field exists in JSONL**; extractor fails closed (`rc=2`) unless the path is listed in `[personality] transcript_paths` or `--confirm-workspace <name>` is passed. Unknown schemas fail closed (`rc=3`).

## 7.4 Clean-VM Verification Baseline (`S3.1`)
Verified inside a clean Tart `2.42.0` `macos-golden-gate-vanilla:latest` virtual machine (VM) (`macOS 27.2` Build `26B123`, `100 GB` disk) with Gatekeeper restored (`spctl --global-enable`), standard passworded `sudo`, no Homebrew, and no pre-existing `~/.claude` or `~/.gemini`:
- **Always-on totals (`2mod`):** `12,186 B` (`claude`) / `12,405 B` (`agy`) vs. `55,000 B` ceiling.
- **Sentinel probes:** `5/5` expected sentinels in `claude -p`; `6/6` in `agy --mode plan -p`.
- **Workspace isolation (`/context`):** `6` workspace memory files (`5.3k` tokens) and `38` skills (`8` workspace + Claude Code built-ins, `6.1k` tokens), zero personal host files.
