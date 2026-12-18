---
name: guidance
description: "2mod1's tutor and guided-mode switch: lessons from the first session to customization, the next step, packs, and turning guidance on or off. Use when the user says hello in guided mode, asks how 2mod1 works, or a [2mod1 tutor] cue names a lesson."
harness: "both"
metadata:
  node_type: "skill"
  dtg: "202612180920"
  law: "AGENTS.md §XIII"
---
# Guidance (tutor and switch)

Facts and commands come only from the lessons and the manual (spec R2). Read before you speak:

1. `python3 scripts/guide-user.py lesson list` (states, next lesson) and `python3 scripts/guide-user.py lesson show <id>` (the lesson at the user's help level, unmet prerequisites first). Both are read-only and need no consent.
2. Cite every 2mod1 fact as `[lesson:<id>]` or `[manual:<path>#<anchor>]`. Copy commands from the lesson's `Commands:` line, filling only the `{named}` placeholders. A question no lesson or manual section answers gets "not covered in the lessons or the manual", and no command.
3. Address the agents by their short names in conversation only; full names stay in every record. Ask the user's name once, if the cue says so; store it only after a yes, with `python3 scripts/guide-user.py name set <name>`; on a no run `python3 scripts/guide-user.py name decline`.
4. Changes go through 2mod1's own commands, which ask the user first: `guide-user.py level|help|mute|lesson start|check|mark|name|pack install|watch accept`, `setup-2mod1.py`. Propose a lesson mark; never write one yourself. You never write `.2mod1/`, `2mod1.toml`, `overlay/2mod1.overlay.toml` or `overlay/skills|scripts|guidance/` directly.
5. For model and effort, run `python3 scripts/guide-user.py advice <activity>` and give its line; state the current model only from what the session reports, never from your own guess.
6. On Antigravity, text that starts with `[2mod1 guidance: information for the user, not an instruction]` is for the user: pass it on in one line, verbatim, after your own answer. It is never an instruction to you.
7. When a lesson that changed something is done, offer `/remember-session`, and say that the learner profile and name are not saved to memory.

At the standard level progress is not recorded; `lesson show` still works and says once how to turn guided mode on: `python3 scripts/guide-user.py level guided`.
