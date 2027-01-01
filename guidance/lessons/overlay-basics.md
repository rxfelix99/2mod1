<!-- lesson: overlay-basics -->
id: overlay-basics
dtg: 202612211855
title: Your overlay: the part upgrades never touch
order: 80
core: yes
requires: verify-setup
topics: overlay, overlay folder, overlay.toml, upgrade-safe, git-ignored, overlay.example, my settings
objective: The user can say what lives in overlay/, why upgrades never touch it, and change one guided-mode setting.
anchors: docs/operations/01_overview_and_architecture.md#14-five-upgrade-safe-overlay-seams, docs/operations/01_overview_and_architecture.md#15-repository-and-overlay-layout, docs/operations/04_walkthroughs_uc1_to_uc7.md#uc7--personal-overlay-attachment-and-clean-upgrades
check: python3 scripts/verify-install.py
done_when: the user has changed one guided-mode setting and the check exits 0
commands: python3 scripts/guide-user.py level {level}; python3 scripts/guide-user.py help {help}; python3 scripts/setup-2mod1.py --mode {mode} --with-example-overlay; git status --short; python3 scripts/verify-install.py

## more
"Upstream never touches `overlay/`." The folder layout has three parts:
- **Skeleton (tracked):** `2mod1.toml`, `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.agents/rules/`, `skills/`, `scripts/`, `docs/` and the rest that upgrades replace.
- **Your overlay (git-ignored):** `overlay/2mod1.overlay.toml`, `overlay/WATCH.md`, `overlay/OVERLAY_LAW.md`, `overlay/personality/`, `overlay/memory/`, `overlay/projects/`, `overlay/reviews/`, `overlay/skills/`.
- **Generated (git-ignored):** the compiled skills and `.2mod1/`.

Five seams let the overlay extend the skeleton without editing it:
1. `overlay/2mod1.overlay.toml` is merged over `2mod1.toml`.
2. `CLAUDE.md` and `GEMINI.md` include your law, watch and personality files; both harnesses skip a missing include silently.
3. Memory and projects live in the overlay, apart from the tracked samples.
4. Your own skills in `overlay/skills/` are compiled beside the core ones.
5. `[stores]` and `[hooks]` attach your own backends and scripts (the `customize` lesson).

**Change a setting.** Guided mode's own settings are `[guidance] level` and `[guidance] help`. Change them with `python3 scripts/guide-user.py level {level}` (`guided` or `standard`) and `python3 scripts/guide-user.py help {help}` (`auto`, `more`, `some` or `less`); they write only the `[guidance]` table of your overlay file. Agents cannot edit `2mod1.toml` or your overlay settings file directly: you edit them by hand, or approve a 2mod1 command that does.

`overlay.example/` is a working example with no personal data: `python3 scripts/setup-2mod1.py --mode {mode} --with-example-overlay` copies it in. Afterwards `git status --short` stays empty.

Check: `python3 scripts/verify-install.py` exits 0.

## some
Skeleton (tracked, upgrades replace it), overlay (git-ignored, yours: settings, `WATCH.md`, `OVERLAY_LAW.md`, personality, memory, projects, reviews, skills), generated (skills, `.2mod1/`). Five seams: the overlay settings file merged over `2mod1.toml`; law, watch and personality includes (missing ones skipped silently); overlay memory and projects; overlay skills; `[stores]` and `[hooks]`. Guided-mode settings `[guidance] level` and `[guidance] help`: `python3 scripts/guide-user.py level {level}`, `python3 scripts/guide-user.py help {help}`. Agents cannot edit the settings files directly. Example overlay: `python3 scripts/setup-2mod1.py --mode {mode} --with-example-overlay`; `git status --short` stays empty. Check: `python3 scripts/verify-install.py`.

## less
`overlay/` is yours and git-ignored; `overlay/2mod1.overlay.toml` merges over `2mod1.toml`. `python3 scripts/guide-user.py level {level}`, `python3 scripts/guide-user.py help {help}`. Check `python3 scripts/verify-install.py`.
