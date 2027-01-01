<!-- lesson: customize -->
id: customize
dtg: 202612291709
title: Customizing through the overlay
order: 160
core: no
requires: overlay-basics
topics: customize, customise, my own rules, overlay law, my own skill, custom skill, hooks, custom store, override a skill, mute a hint
objective: The user can add their own rule, skill or hook through the overlay without touching a tracked file, and tune guided mode.
anchors: docs/operations/01_overview_and_architecture.md#14-five-upgrade-safe-overlay-seams, docs/operations/03_connecting_harnesses_and_agents.md#36-measured-cross-harness-traps, docs/reference/06_overlay_hooks_contract.md, docs/reference/03_configuration_2mod1_toml.md
check: python3 scripts/verify-install.py
done_when: the user has added one rule, skill or hook and the check exits 0 with git status --short empty
commands: python3 scripts/sync-skills.py; python3 scripts/verify-install.py; git status --short; python3 scripts/guide-user.py mute {hint_id}; python3 scripts/guide-user.py unmute {hint_id}; python3 scripts/guide-user.py help {help}; python3 scripts/guide-user.py watch status; python3 scripts/guide-user.py watch accept

## more
Everything here goes in `overlay/`; no tracked file changes, so `git status --short` stays empty.

**Your own rules:** `overlay/OVERLAY_LAW.md`, loaded every turn after `AGENTS.md`, at most 10,500 bytes. The cap matters: Antigravity expands includes inline and silently drops whatever lies past 24,000 bytes, so `python3 scripts/verify-install.py` checks the expanded size. Both harnesses also skip a missing include silently; `scripts/verify-install.py` reports which overlay files it found.

**Your own skills:** `overlay/skills/<name>/SKILL.md`, then `python3 scripts/sync-skills.py`. A skill with a core skill's name stops the rebuild with exit 2, unless the name is listed in `[overlay] override_skills`.

**Hooks and stores:** scripts listed in `[hooks] session_start`, `[hooks] user_prompt_submit`, `[hooks] pre_invocation` or `[hooks] pre_tool_use` run after 2mod1's own, with the same input; a non-zero exit stops the chain. `[stores] project_store` set to `custom` hands project commands to your own backend. A list under `[hard_stops]` in your overlay adds to the shipped one.

**Who edits:** agents cannot write `overlay/skills/`, `overlay/scripts/`, `overlay/guidance/` or the settings files directly. The agent drafts; you copy the file in by hand or approve a 2mod1 command. A change no 2mod1 command made is reported at the next session start: `python3 scripts/guide-user.py watch status` shows it, and `python3 scripts/guide-user.py watch accept` records it as yours.

**Guided mode itself:** `python3 scripts/guide-user.py mute {hint_id}` silences one hint (`python3 scripts/guide-user.py unmute {hint_id}` brings it back); `python3 scripts/guide-user.py help {help}` sets how much it says. Your own lessons in `overlay/guidance/lessons/` replace core lessons with the same id.

Check: `python3 scripts/verify-install.py` exits 0 and `git status --short` is empty.

## some
All in `overlay/`. Rules: `overlay/OVERLAY_LAW.md`, 10,500 B (Antigravity drops past 24,000 B expanded; `scripts/verify-install.py` checks). Skills: `overlay/skills/<name>/SKILL.md`, then `python3 scripts/sync-skills.py`; a core name needs `[overlay] override_skills`. Hooks: `[hooks] pre_tool_use` and the other three events run after 2mod1's own; `[stores] project_store` = `custom` for your backend. Agents cannot write overlay skills, scripts, guidance or settings: you copy or approve; `python3 scripts/guide-user.py watch status` and `python3 scripts/guide-user.py watch accept` handle hand changes. Tune: `python3 scripts/guide-user.py mute {hint_id}`, `python3 scripts/guide-user.py help {help}`. Check `python3 scripts/verify-install.py`, `git status --short`.

## less
`overlay/OVERLAY_LAW.md` (10,500 B); `overlay/skills/` then `python3 scripts/sync-skills.py`; `[hooks] pre_tool_use`; `[stores] project_store`. `python3 scripts/guide-user.py watch accept` for hand changes.
