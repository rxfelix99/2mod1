<!-- lesson: upgrades -->
id: upgrades
dtg: 202612211855
title: Upgrading, and versioning your overlay
order: 90
core: no
requires: overlay-basics
topics: upgrade, upgrading, new release, new version, git pull, update notice, version my overlay
objective: The user can upgrade 2mod1 without conflicts and, if they want, give the overlay its own history.
anchors: docs/operations/02_installation_and_setup.md#26-upstream-upgrades-without-conflicts, docs/operations/02_installation_and_setup.md#27-versioning-your-own-law-and-skills
check: python3 scripts/verify-install.py
done_when: the check exits 0 after an upgrade, or the user marks it with lesson mark upgrades known
commands: git status --short; git pull --ff-only origin main; python3 scripts/sync-skills.py; python3 scripts/verify-install.py; git init --separate-git-dir {path} overlay

## more
All your changing state lives in the git-ignored overlay, so an upgrade is a fast-forward:
1. `git status --short`: expect no output.
2. `git pull --ff-only origin main`
3. `python3 scripts/sync-skills.py`
4. `python3 scripts/verify-install.py`

**Update notice.** At session start, at most once every 7 days, 2mod1 asks the remote you cloned from for its release tags (one anonymous request, 5 seconds at most). If a newer release exists, the agent says so in one line and names the commands above. Nothing is downloaded; one small file, `.2mod1/update_check.json`, remembers the last ask. Turn it off with `[updates] check` set to false in `2mod1.toml`, or change `[updates] interval_days`.

Installed packs are copies in your overlay: re-copy one after an upgrade if you want its newer version.

**Versioning your overlay.** The overlay has no history unless you give it one. Make it its own repository, with the Git folder outside any cloud-synced folder, because a sync client that rewrites files under `.git` corrupts it: `git init --separate-git-dir {path} overlay`. Use an allow-list `.gitignore` (`*` first, then a `!` line per path you track), give each agent a commit prefix, and check the prefix in a `commit-msg` hook, since both agents commit under your Git identity.

## some
Upgrade: `git status --short` (empty), `git pull --ff-only origin main`, `python3 scripts/sync-skills.py`, `python3 scripts/verify-install.py`. The update notice asks the remote for tags at most every 7 days and changes nothing; `[updates] check` turns it off, `[updates] interval_days` sets the cadence. Re-copy packs to get their new versions. To version the overlay: `git init --separate-git-dir {path} overlay` with the Git folder outside cloud sync, an allow-list `.gitignore`, and a `commit-msg` hook checking each agent's prefix.

## less
`git status --short`, `git pull --ff-only origin main`, `python3 scripts/sync-skills.py`, `python3 scripts/verify-install.py`. Notice: `[updates] check`. Overlay history: `git init --separate-git-dir {path} overlay`.
