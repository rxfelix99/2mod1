<!-- DTG: 202612181619 -->
# mac-posture — reference overlay pack

A zero-dependency (Python 3.9+ standard library and stock macOS tools) security audit of the Mac you are on, plus a log triage that reads the unified log for failed logins, refused sudo, SSH attempts and new background items. Neither changes anything or needs sudo. Each run is kept as a dated record, the next run reports what drifted, and in `2mod` mode the off-watch exec reviews the findings when something actionable changed, including the list of enabled sharing services. It changes nothing in the core skeleton.

| File | Role |
|---|---|
| `scripts/posture_lib.py` | Check table, parsers, sanitizer, records, drift |
| `scripts/audit-mac.py` | Runs the checks and writes one record |
| `scripts/diff-posture.py` | Reports drift; tracks which record was reviewed |
| `scripts/render-posture.py` | Airlocked text of a record, for the peer reviewer |
| `scripts/triage-logs.py` | Reads the unified log since the last run and writes one events record |
| `scripts/triage_lib.py` | Log predicates, parsers, bounds, baseline joins, rendering |
| `scripts/notify-posture.py` | Optional: one Messages text when a review is due or a triage flag is unreviewed |
| `scripts/notify_lib.py` | Notifier config checks, fixed-vocabulary text, sender |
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

**Compare the records you name, not the latest pair.** `diff-posture.py` reports the newest record against the one before it and against the last reviewed one. A routine run between a pre-update audit and its post-update audit therefore hides the baseline. Around an operating-system update, take the audit before and the audit after, then diff those two by name: point `--dir` at a folder that holds only those two records, and run the diff there.

## Log triage

```bash
python3 overlay/scripts/triage-logs.py
```

Reads the unified log with fixed predicates (no sudo, no dialog) and records, per run, in `overlay/audits/mac-posture/events/`:

- **E1 failed local authentication.** Counts *attempts*, not log lines: one account's failures within 5 seconds are one attempt, and a screen-lock failure is tagged, not counted twice. Accounts are named by looking up the account table once, never from log text. Three or more attempts per hour in each of three consecutive hours, across runs, is flagged as `sustained failures` (a stale saved password and guessing look alike; the report names the account, not a cause).
- **E2 sudo refusals.** Counts refused `sudo` attempts by user and reason (wrong password, password required, not in sudoers). **macOS logs refusals only: a successful `sudo` leaves no line in the log you can read without root (measured on 27.2.1), so `0` here never means sudo went unused.** Someone without sudo rights trying it, or three refusals by one user in a run, flag `sudo refused`; a single mistyped password does not.
- **E3 SSH attempts**: accepted, failed and invalid-user logins by source address and user, one entry per connection (macOS writes several lines for one failed login). Accepted logins are logged at Info level, so this class reads with `--info`; macOS 27.2.1 keeps that line, the only one naming the source, for minutes only. Older accepted logins are counted once per connection from the PAM credential lines sshd also writes, with source `unknown`, and the report says so. An account with a Kerberos principal or an NTLM password may not write those lines, so its older logins may be missing.
- **E4 new launch agents and background items**: registrations macOS logged, joined to the newest audit's inventory. A first-seen item is logged at Info level with its plist path in the clear (`new item=… url=file://…`); when the audit does not list that path, it is flagged `unrecorded persistence`. Re-registrations of items macOS already knows hide the path (`<private>`); those are counted, not flagged.

Each run reads from the previous run's end (the last 24 hours on the first run). **The log keeps only about a day**, so a class never reports a silent zero for time the log no longer holds: it says `coverage gap` with the dates. If a trivial read of the log comes back empty (for example a standard user), every class says `needs_admin` and not `0`.

A flag (`sustained failures`, `sudo refused`, `new source` for an accepted SSH login from an unseen address, `contradiction` for SSH activity while the audit says Remote Login is off, `unrecorded persistence`) makes a peer review due, as `diff-posture.py` reports. Before a review, private source addresses are cut to their /24 (IPv4) or /64 (IPv6); public ones go in full.

## Notification (optional, off by default)

The pack never contacts you unless you switch this on. When enabled, `notify-posture.py` sends one iMessage text when a peer review is due or the newest triage record carries a flag nobody has reviewed. It reads the same records as `diff-posture.py`; it changes no setting.

Switch it on, from the workspace root (use an iMessage-enabled phone number or email, your own or one you control):

```bash
mkdir -p overlay/notify && chmod 700 overlay/notify
printf '{"enabled": true, "recipient": "+15551234567"}\n' > overlay/notify/mac-posture.json
chmod 600 overlay/notify/mac-posture.json
python3 overlay/scripts/notify-posture.py --test
```

`--test` sends a fixed test text. **The first send makes macOS ask whether this app may control Messages (Automation consent).** Answer it, then confirm the text arrived. If you refused it, switch Messages on again under System Settings > Privacy & Security > Automation, for the app that ran the script. The Mac must be signed in to iMessage; the pack does not sign in for you.

Run `python3 overlay/scripts/notify-posture.py` after an audit or a triage (the audit skill does it), or from your own scheduler. `--dry-run` prints the text and sends nothing.

- The recipient lives only in `overlay/notify/mac-posture.json`. The script refuses a config that is a link, is owned by another user or is readable by others, and a recipient that is not a plain phone number or email address.
- The text is fixed wording plus counts of flag kinds, such as `mac-posture: peer review due (a check changed status); log flags: sudo refused x1.` It never carries an account name, source address, path or any other value read from a record or the log, so a hostile log line cannot reach your phone.
- Each condition is sent once: `overlay/notify/mac-posture.state.json` keeps a fingerprint (record names and counts), not the text. A later audit or triage record that is again due or flagged sends again.
- If the send fails, nothing is marked as sent and the next run retries. Exit code 3, with the reason on `| ` lines.
- Messages sends your text through Apple's service; the text names no private detail. `overlay/` may be a git repository of your own: do not push `overlay/notify/` to a shared remote.


## Admin-only checks (optional)

Boot security policy, listening sockets of all processes, system profiles, the FileVault user list (`A04`: who `fdesetup list` names, whether or not FileVault is on; see `C04`), passwordless sudo grants and background (login) items need root. The audit never runs `sfltool dumpbtm` itself, because macOS answers an unprivileged call with an admin password dialog; check `C21` therefore always shows `needs_admin`, and the items appear under `A06`. Until you collect them they show `needs_admin`; a collection older than 7 days counts as not collected.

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

`overlay/audits/mac-posture/<YYYYMMDDTHHMMSSZ>.json` (UTC), schema `mac_posture/1`; triage records in `events/` beside them, schema `mac_posture_events/1`; mode `0600`, never overwritten. Home paths are written as `~`, and UUID-shaped strings are removed.

**The records still name user accounts, source addresses of SSH attempts, installed software and exposed services.** `overlay/` may be a git repository of your own: never push `overlay/audits/` to a shared remote.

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
- Output wording differs between macOS releases; an unfamiliar answer shows as `unreadable`, and an unfamiliar log line is ignored (E3 counts them as `ignored`).
- Log triage sees what the unified log still holds (about a day) and what an unprivileged user may read. A burst of failures that straddles two runs can count as two attempts.
- The notifier was written against Messages' AppleScript interface and tested with a recorder, not a live Apple account; `--test` is how you check it on your Mac.
- E3 and E4 parse OpenSSH's and macOS's current wording; macOS may change it.

## Related tools

The [macOS Security Compliance Project](https://pages.nist.gov/macos_security/) generates organizational baselines with remediation, for administrators and MDM. [Lynis](https://github.com/CISOfy/lynis) is a cross-platform hardening audit. [osquery](https://osquery.readthedocs.io/) exposes the operating system as SQL tables and is installed separately. This pack is smaller than all three; what it adds is dated records, drift and a second reviewer, with nothing to install.

## Test

```bash
python3 -m unittest discover -s packs/mac-posture/tests
```
