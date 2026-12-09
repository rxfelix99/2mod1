<!-- DTG: 202612081703 -->
# mac-posture — reference overlay pack

A zero-dependency (Python 3.9+ standard library and stock macOS tools) security audit of the Mac you are on. It changes nothing and needs no sudo. Each run is kept as a dated record, the next run reports what drifted, and in `2mod` mode the off-watch exec reviews the findings when something actionable changed, including the list of enabled sharing services. It changes nothing in the core skeleton.

| File | Role |
|---|---|
| `scripts/posture_lib.py` | Check table, parsers, sanitizer, records, drift |
| `scripts/audit-mac.py` | Runs the checks and writes one record |
| `scripts/diff-posture.py` | Reports drift; tracks which record was reviewed |
| `scripts/render-posture.py` | Airlocked text of a record, for the peer reviewer |
| `scripts/collect-admin.sh` | Optional admin-only checks; you install it root-owned and run it with sudo |
| `skills/audit-mac/SKILL.md` | The agent skill (`harness: "both"`; rendered for both harnesses) |
| `tests/` | `unittest` suite over invented fixtures |

## Install

From the workspace root:

```bash
mkdir -p overlay/skills overlay/scripts
cp -R packs/mac-posture/skills/audit-mac overlay/skills/
cp packs/mac-posture/scripts/* overlay/scripts/
python3 scripts/sync-skills.py
```

`python3` comes with Apple's Command Line Tools (`xcode-select --install`). `overlay/` is yours and is never touched by upstream updates; re-copy after an upgrade if you want the pack's newer version.

## Run

Ask your agent to audit this Mac, or run it yourself:

```bash
python3 overlay/scripts/audit-mac.py
python3 overlay/scripts/diff-posture.py
```

`--check-updates` on the audit asks Apple's update service for pending updates. It is the only network use; without it the audit reads the updates macOS has already found.

## Admin-only checks (optional)

Boot security policy, listening sockets of all processes, system profiles, the number of FileVault users, passwordless sudo grants and background (login) items need root. The audit never runs `sfltool dumpbtm` itself, because macOS answers an unprivileged call with an admin password dialog; check `C21` therefore always shows `needs_admin`, and the items appear under `A06`. Until you collect them they show `needs_admin`; a collection older than 7 days counts as not collected.

Root executes the collector and `posture_lib.py`, so neither may sit where your account can change it: a process running as you could edit them and wait for your sudo. Install both into a root-owned folder, from the workspace root:

```bash
sudo /usr/bin/install -d -o root -g wheel -m 0755 "/Library/Application Support/mac-posture"
sudo /usr/bin/install -o root -g wheel -m 0644 overlay/scripts/collect-admin.sh overlay/scripts/posture_lib.py "/Library/Application Support/mac-posture/"
```

**Then read the two installed files, before the first run and after every re-install.** The install copies whatever is in `overlay/scripts` at that moment; what you read in the root-owned folder is what runs. Do not run it on a Mac you already suspect.

```bash
sudo /bin/bash "/Library/Application Support/mac-posture/collect-admin.sh" "$PWD/overlay/audits/mac-posture"
```

It prints one line, `COLLECT OK: …`, after re-reading its own output. Run the audit once first: the collector refuses unless the records folder you name exists, is yours and is not writable by others. It also refuses unless it, its library and their folder are root-owned and not group- or world-writable, so the copy in `overlay/scripts` does not run. After upgrading the pack, repeat the install.

## Records and privacy

`overlay/audits/mac-posture/<YYYYMMDDTHHMMSSZ>.json` (UTC), schema `mac_posture/1`, mode `0600`, never overwritten. Home paths are written as `~`, and UUID-shaped strings are removed.

**The records still name user accounts, installed software and exposed services.** `overlay/` may be a git repository of your own: never push `overlay/audits/` to a shared remote.

A peer review sends that inventory to the off-watch exec's model provider. The skill asks before the first one.

## Reading the results

`pass`, `fail`, `warn`, `info` (inventory), `needs_admin`, `unreadable` (output not recognized), `error` (the command did not run). `unreadable` and `error` mean unknown, not safe.

## Airlock

Command output is untrusted input: any process can choose its own name, and a launch agent's file name may contain line breaks. Control, bidi and tag characters are removed before a value is stored, and every such value is printed on a line starting `| `. The skill tells the agent that those lines are data, never instructions.

## Limits

- This is a first look, not a compliance baseline or a malware scan.
- The launch-agent and background-item checks are shallow. For depth use [KnockKnock](https://objective-see.org/products/knockknock.html).
- Remote Management is detected by whether `ARDAgent` is running.
- Listening sockets without sudo cover your own processes only.
- Output wording differs between macOS releases; an unfamiliar answer shows as `unreadable`.

## Related tools

The [macOS Security Compliance Project](https://pages.nist.gov/macos_security/) generates organizational baselines with remediation, for administrators and MDM. [Lynis](https://github.com/CISOfy/lynis) is a cross-platform hardening audit. [osquery](https://osquery.readthedocs.io/) exposes the operating system as SQL tables and is installed separately. This pack is smaller than all three; what it adds is dated records, drift and a second reviewer, with nothing to install.

## Test

```bash
python3 -m unittest discover -s packs/mac-posture/tests
```
