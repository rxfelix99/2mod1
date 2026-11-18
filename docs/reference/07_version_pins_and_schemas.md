<!-- DTG: 202611180936 -->
# Section 7 — Version Pins and Transcript Schemas

## 7.1 Pinned Tool Versions (`2mod1.toml` `[versions]`)
- **Claude Code CLI (`claude`):** `2.1.304`
- **Google Antigravity CLI (`agy`):** `1.5.11`
- **Python:** `3.9+` (tested on stock macOS `3.9.6` and Homebrew `3.15.1`)
- **SQLite:** `3.35+` with `fts5` enabled (`3.54.0` verified)

## 7.2 Headless Peer-Review Invocation
- `claude -p --model <model> --tools "" --permission-mode plan "<prompt>"`
- `agy --mode plan --model <model> -p "<prompt>"` *(flags first, `-p` last)*

## 7.3 Pinned `P1`–`P7` Transcript Schemas (`scripts/extract-personality.py`)
- **Claude Code (`2.1.304`):** JSONL with `type` (`user`, `assistant`, `api-request-blob`, etc.), `cwd`, `isSidechain`, `promptSource`/`turnOrigin`, `message.content`. Extractor keeps `user`/`assistant` with `isSidechain == false` and matching `cwd`, dropping `api-request-blob`, `tool_result`, and `<system-reminder>` blocks.
- **Antigravity (`1.5.11`):** JSONL (`transcript_full.jsonl`) with `step_index`, `source` (`USER_EXPLICIT`, `MODEL`), `type` (`USER_INPUT`, `PLANNER_RESPONSE`), `content`. **No `workspace` field exists in JSONL**; extractor fails closed (`rc=2`) unless the path is in `[personality] transcript_paths` or `--confirm-workspace <name>` is passed. Unknown schemas fail closed (`rc=3`).
