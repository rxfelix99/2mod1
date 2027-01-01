<!-- lesson: packs -->
id: packs
dtg: 202612211855
title: Add-on packs
order: 100
core: no
requires: overlay-basics
topics: pack, packs, add-on, add-ons, add-on packs, ics-travel, mac-posture
objective: The user can say what each pack does and install one.
anchors: docs/reference/05_skills_reference.md#optional-overlay-packs, packs/ics-travel/README.md, packs/ics-travel/README.md#feed-url-a-secret, packs/mac-posture/README.md, packs/mac-posture/README.md#run
check:
done_when: the user has installed a pack or chosen none; the user marks it with lesson mark packs done or skipped
commands: python3 scripts/guide-user.py pack list; python3 scripts/guide-user.py pack install {pack}; python3 overlay/scripts/fetch-ics.py; python3 overlay/scripts/audit-mac.py; python3 overlay/scripts/diff-posture.py; /query-travel; /audit-mac

## more
Packs are optional add-ons that ship with 2mod1 but are not installed until you ask. Each copies a skill and its scripts into your overlay and changes nothing in the core. `python3 scripts/guide-user.py pack list` shows them; two exist:

**`ics-travel`: an itinerary reader.** A fetcher turns a private `.ics` calendar feed into a local, read-only cache, and the `/query-travel` skill answers travel questions (flights, trips, hotels) from that cache alone. It reads your itinerary; it does not manage your calendar. The feed address usually contains its access token, so keep it out of the workspace, in your shell profile as `ICS_FEED_URL`; then `python3 overlay/scripts/fetch-ics.py` fills the cache. The address is never written to the cache or printed.

**`mac-posture`: a Mac security check.** A read-only security audit of the Mac you are on, plus a log triage for failed logins, refused sudo, SSH attempts and new background items. It changes nothing and needs no sudo. Each run is kept as a dated record and the next run reports what changed; in two-model mode the off-watch executive reviews the findings when something actionable changed. Ask the agent to run `/audit-mac`, or run `python3 overlay/scripts/audit-mac.py` and then `python3 overlay/scripts/diff-posture.py`. An optional admin-only collector is described in the pack's README.

**Install** with `python3 scripts/guide-user.py pack install {pack}`. It does the README's own steps (copy the skill and scripts into `overlay/`, then rebuild the skills) and prints what it copied; the harness asks you to approve it first. Each pack's README has the details.

## some
Optional, not installed until asked; `python3 scripts/guide-user.py pack list`.
`ics-travel`: turns a private `.ics` feed into a local read-only cache and answers travel questions with `/query-travel`; it reads an itinerary, it does not manage a calendar. Keep the feed address (a secret) in `ICS_FEED_URL` in your shell profile; fill the cache with `python3 overlay/scripts/fetch-ics.py`.
`mac-posture`: a read-only audit of this Mac plus log triage (failed logins, refused sudo, SSH attempts, new background items); no changes, no sudo; dated records with drift; `/audit-mac`, or `python3 overlay/scripts/audit-mac.py` then `python3 overlay/scripts/diff-posture.py`.
Install: `python3 scripts/guide-user.py pack install {pack}` (asks first).

## less
`python3 scripts/guide-user.py pack list`; `python3 scripts/guide-user.py pack install {pack}`. `ics-travel`: itinerary answers from a local `.ics` cache (`/query-travel`). `mac-posture`: read-only Mac audit and log triage (`/audit-mac`).
