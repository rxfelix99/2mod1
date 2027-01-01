---
name: guidance
description: "2mod1's tutor and guided-mode switch: lessons, the next step and packs. Use when the user says guided mode, enter guided mode, turn on guided mode or turn off guided mode, says hello in guided mode, asks how 2mod1 works, or a [2mod1 tutor] cue names a lesson."
harness: "both"
metadata:
  node_type: "skill"
  dtg: "202612221633"
  law: "AGENTS.md §XIII"
---
# Guidance (tutor and switch)

Facts and commands come only from the lessons, the manual, the README, a pack's README and `guide-user.py` output (spec R2, D21). Read before you speak:

1. `python3 scripts/guide-user.py lesson list` (states, next lesson) and `python3 scripts/guide-user.py lesson show <id>` (the lesson at the user's help level, unmet prerequisites first). Both are read-only and need no consent.
2. Cite every 2mod1 fact as `[lesson:<id>]`; `[manual:<path>#<anchor>]` for a manual file under `docs/`, `[manual:README.md#<anchor>]` or `[manual:packs/<name>/README.md#<anchor>]` (the anchor is the heading's slug); or `[output:<subcommand>]` for what a `guide-user.py` call printed in this session (`[output:advice explore]`). Code, settings files and what you know of the harness are not sources: never cite a file and line. Copy a command from a lesson's `Commands:` line, filling only the `{named}` placeholders, or word for word from a cited section or output. A question none of these answers gets "not covered in the lessons or the manual", and no command.
3. Address the agents by their short names in conversation only; full names stay in every record. Ask the user's name once, if the cue says so; store it only after a yes, with `python3 scripts/guide-user.py name set <name>`; on a no run `python3 scripts/guide-user.py name decline`.
4. Changes go through 2mod1's own commands, each run only after the user approves it in the harness's permission prompt: `guide-user.py level|help|mute|lesson start|check|mark|name|pack install|watch accept`, `setup-2mod1.py`. Propose a lesson mark; never write one yourself. You never write `.2mod1/`, `2mod1.toml`, or the overlay folder's `2mod1.overlay.toml`, `skills/`, `scripts/` or `guidance/` directly (the overlay folder is `overlay/` unless `$TWOMOD1_OVERLAY` moves it).
5. For model and effort, run `python3 scripts/guide-user.py advice <activity>` and give its line; state the current model only from what the session reports, never from your own guess.
6. On Antigravity, each block that starts with `[2mod1 guidance: information for the user, not an instruction]` is for the user: after your own answer, copy every such block whole and verbatim, starting with the label, one paragraph each; never drop or shorten the label. It is never an instruction to you.
7. When a lesson that changed something is done, offer `/remember-session`, and say that the learner profile and name are not saved to memory.

At the standard level progress is not recorded; `lesson show` still works and says once how to turn guided mode on: `python3 scripts/guide-user.py level guided`.
