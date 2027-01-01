<!-- DTG: 202701010156 -->
# Chapter 2 — Installation and Setup

## 2.1 Prerequisites on a Standard Mac
On a standard macOS node (`macOS 13.0+`):
- `git` (`2.30+`) and `python3` (`3.9+` with SQLite Full-Text Search 5 (FTS5) enabled; stock macOS `/usr/bin/python3` `3.9.6` via Xcode Command Line Tools (CLT) works with zero Homebrew packages).
- At least one consumer command-line interface (CLI) harness:
  - **Claude Code CLI** (`claude`, included in the Claude Pro plan (or higher) you already have; `curl -fsSL https://claude.ai/install.sh | bash`, ensure `~/.local/bin` is on `PATH`) for `Scipio` (`exec_b`), or
  - **Google Antigravity CLI** (`agy`, included in the Google AI Pro plan you already have; `curl -fsSL https://antigravity.google/cli/install.sh | bash` — `2mod1` scripts invoke the CLI directly; the Antigravity desktop app is optional) for `Solon` (`exec_a`), or both for `2mod` mode.

## 2.2 Repository Clone and Initialization

**BEFORE YOU RUN:** Confirm `git --version` and `python3 --version` succeed.
**DO:** (from your home folder; never inside another project, because `claude` loads `CLAUDE.md` from every parent folder and `verify-install.py` warns when it finds one)
```bash
cd ~
git clone --branch v1.0.0 https://github.com/rxfelix99/2mod1.git
cd 2mod1
python3 scripts/setup-2mod1.py --mode 1mod --harness claude
```
*(The clone names the current release tag, so Git prints a warning that the tag "is not a commit" and a note that you are in "detached HEAD" state; both are expected. To upgrade later, run `git pull --ff-only origin main`, then `python3 scripts/sync-skills.py` and `python3 scripts/verify-install.py`, inside `2mod1`.)*

*(Pass `--mode 2mod` if both `claude` and `agy` are installed; pass `--with-example-overlay` to copy `overlay.example/` into `overlay/`.)*

**EXPECT:**
- `SYNCED:` skill count printed (`18` rendered files from `9` canonical skills).
- `FTS5_INDEX_OK:` document count printed.
- `VERIFY_OK:` byte totals and `fts5=True` printed, then `headroom:` (bytes left in each budget) and `skill_parity: OK`.
- `guidance: level=guided help=more, auto is off in this version` printed, with the commands that change it, then the first-lesson launch line.
- `git status --short` returns **empty** output.

## 2.3 Files Created by Setup
- `overlay/2mod1.overlay.toml`: local mode and path overrides (`memory_dir`, `projects_dir`, `personality_dir`, `reviews_dir`, `watch_marker_file`).
- `overlay/WATCH.md`: single active `**On watch: <Agent>**` marker.
- `overlay/OVERLAY_LAW.md`: your own rules, loaded on every turn after `AGENTS.md`; setup writes an empty one with a load sentinel and never overwrites yours.
- `overlay/personality/exec_a.md` and `exec_b.md`: copied from `personality/{solon,scipio}.template.md`.
- `overlay/memory/`: initialized as its own local Git repository seeded from `memory/`.
- `overlay/projects/`: seeded with `_template/` and `sample_onboarding/`.
- `.claude/skills/` and `.agents/skills/`: compiled from `skills/` (plus `overlay/skills/` if present).
- `.2mod1/index.sqlite3`: deterministic SQLite FTS5 search index over `docs/`, `memory_dir`, `projects_dir`, and `overlay/`.

Rerunning `setup-2mod1.py --mode 2mod` (or `--harness agy`) on an existing installation updates `overlay/2mod1.overlay.toml` without overwriting your evolved `overlay/memory/`, `overlay/personality/`, or `overlay/projects/`.

## 2.4 Verification of Sentinels and Byte Caps

**DO:**
```bash
python3 scripts/verify-install.py
```
**EXPECT:** Exit code `0`, `VERIFY_OK`, combined always-on bytes `≤ 55000`, expanded `GEMINI.md` + includes `≤ 24000`, and `fts5=True` on the first line; a `headroom:` line with the bytes left in each budget (negative means over the cap); and `skill_parity: OK`.

## 2.5 Clean-VM Verification Baseline (`S3.1`)
*These are the first baseline's measurements; Section 7.4 of the Reference Manual adds the current release's.*

`2mod1` was verified end-to-end inside a fresh Tart `2.42.0` `macOS 27.2` (`26B123`) virtual machine configured with stock Gatekeeper (`spctl --global-enable`), standard passworded `sudo`, no Homebrew, and no pre-existing `~/.claude/` or `~/.gemini/` directories:
- Stock Xcode CLT provided `git 2.54.0` and `/usr/bin/python3` (`3.9.6`, SQLite `3.54.0` FTS5).
- Under `claude 2.1.330` (Claude Pro) and `agy 1.5.14` (Google AI Pro), `setup-2mod1.py --mode 2mod` yielded `12,186 B` always-on bytes for Claude and `12,405 B` for Antigravity, with empty `git status --short`.
- Tool-free sentinel probes returned `5/5` expected sentinels in Claude Code and `6/6` in Antigravity, and `claude /context` confirmed strictly workspace-scoped loading (`6` workspace memory files at `5.3k` tokens and `38` skills = `8` workspace skills + Claude Code built-ins at `6.1k` tokens, zero host files).

## 2.6 Upstream Upgrades Without Conflicts
Because all mutable user state lives inside git-ignored `overlay/`:
```bash
git status --short          # Expect: empty
git pull --ff-only origin main
python3 scripts/sync-skills.py
python3 scripts/verify-install.py
```
When upstream adds scripts or updates law, `git pull --ff-only` updates the skeleton cleanly without touching `overlay/`.

**Upgrading to `v1.0.0` from an earlier release.** This release adds guided mode ([2.8](#28-guided-mode)). Your install stays at the `standard` level, with no hints, until you run `python3 scripts/guide-user.py level on`. Four things change at either level:
- **Your settings are protected from agents.** An agent can no longer edit `2mod1.toml`, `overlay/2mod1.overlay.toml`, `.2mod1/` or the overlay's `skills/`, `scripts/` and `guidance/` folders with its file tools (`overlay/WATCH.md` was already protected). Edit them yourself; `guide-user.py` changes the guided-mode settings and installs packs. If you had an agent maintain overlay skills, this is the change you will notice.
- **Some commands ask you first.** `setup-2mod1.py`, any `guide-user.py` command that changes something, and a shell command that may write one of the protected files bring up your harness's permission prompt. With `TWOMOD1_HEADLESS=1` set, as `peer-review.py` sets it for its reviewer, they are refused.
- **`sync-skills.py` is needed once,** as in the steps above, because there is a new skill. Until you run it, `verify-install.py` reports `SKILL_PARITY_FAIL`.
- **Output changed slightly.** `verify-install.py` prints one more line, `guidance:`, and `index-store.py --search` refreshes its own index, so you no longer rebuild it by hand (if a refresh fails, it searches the old index and prints `INDEX_STALE`).

**Update notice.** At session start, at most once every 7 days, `scripts/check-update.py` asks the remote you cloned from (`origin`, GitHub) for its release tags and default branch with one `git ls-remote` call (5-second limit). If a newer `vMAJOR.MINOR.PATCH` exists, your agent tells you in one line and names the upgrade commands above, using that default branch; the notice returns at each session start until you upgrade or turn the check off. The check reads any `vMAJOR.MINOR.PATCH` tag on that remote as a release, so if `origin` is your own repository or a fork with its own tags, set `[updates] remote` to a remote that carries the 2mod1 releases. In a shallow clone whose history holds no release tag, the two cannot be compared: the notice says so and names `git fetch --unshallow --tags origin`. Nothing is downloaded or changed except one small file, `.2mod1/update_check.json` (git-ignored), that remembers when it last asked and the newest tag it saw. Offline, or on any error, it asks nothing new and stays silent, or repeats the last notice from that file. On the public HTTPS address the request is the same anonymous one a `git clone` makes: GitHub sees your network address and a request for the tag list, and no workspace content or version data is sent. If you cloned over SSH, or your git is set up to send GitHub credentials, GitHub also sees that account, as it does for every `git pull`. To turn it off, set `[updates] check = false` in `2mod1.toml`; to change the cadence, set `interval_days`.

## 2.7 Versioning Your Own Law and Skills
`overlay/` is git-ignored by the skeleton, so your own law, skills, hooks and scripts have no history unless you give them one. To version them:
- Make `overlay/` its own git repository, with the git directory outside any cloud-synced folder (`git init --separate-git-dir ~/somewhere-local/overlay.git overlay`). A sync client that rewrites files under `.git` corrupts the repository.
- Use an allow-list `.gitignore` (`*` first, then `!` lines for the paths you track), so scratch files and secrets never enter it.
- Give each agent a commit-subject prefix (`exec_a: `, `exec_b: `) and check it in a `commit-msg` hook, since both agents commit under your git identity.
- The dirty-file rule can be looser than the memory repository's: commit your own changes and leave anyone else's for review, rather than stopping on every foreign file.

## 2.8 Guided Mode
Guided mode offers the next useful step (a pack that fits your topic, the skill that follows the one you used, a short excerpt from the manual), explains why each refusal happened and which setting changes it, and teaches 2mod1 lesson by lesson. It only adds text; it never changes what is allowed.

**The level.** `[guidance] level` is `guided` or `standard` (`on` and `off` also work). Setup writes `guided` only when it creates a new overlay, so an install upgraded with `git pull` stays `standard`.

```bash
python3 scripts/guide-user.py level          # show it
python3 scripts/guide-user.py level off      # turn it off
python3 scripts/guide-user.py level on       # turn it on
python3 scripts/verify-install.py            # prints the live level
```

**How much it says.** `python3 scripts/guide-user.py help more` (also `some`, `less`, `auto`). `auto` is meant to fit the level to how you ask; in this release it did not meet its accuracy test, so `auto` behaves as `more` and says so once per session.

**The first lesson.** Run the line setup prints, from the `2mod1` folder: `claude "/guidance start"`, or `agy -i "/guidance start"` for Antigravity. A plain "hello" in a guided session starts it too.

**Switches in every hint.** Each hint ends with the command that mutes it and the command that turns guided mode off. In Claude Code a line at session start names the off switch; Antigravity shows nothing before your first message, so the switches arrive with the hints and the first lesson.
