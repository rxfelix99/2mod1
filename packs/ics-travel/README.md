<!-- DTG: 202612291651 -->
# ics-travel — reference overlay pack

A zero-dependency (Python 3.9+ standard library) itinerary pack: a fetcher turns a private `.ics` calendar feed into a local, read-only JSON cache, and a query skill answers travel questions from that cache alone. It is the first reference overlay pack for 2mod1 and changes nothing in the core skeleton.

| File | Role |
|---|---|
| `scripts/ics_lib.py` | Parser: RFC 5545 unfolding, TEXT unescape, `VEVENT` normalization, sanitizing |
| `scripts/fetch-ics.py` | Fetches the feed (or reads `--file`) and writes the cache atomically |
| `scripts/query-ics.py` | Answers from the cache only; refuses a stale cache |
| `skills/query-travel/SKILL.md` | The agent skill (`harness: "both"`; rendered for both harnesses) |
| `tests/` | `unittest` suite over a synthetic fixture |

## Install

From the workspace root:

```bash
mkdir -p overlay/skills overlay/scripts
cp -R packs/ics-travel/skills/query-travel overlay/skills/
cp packs/ics-travel/scripts/*.py overlay/scripts/
python3 scripts/sync-skills.py
```

`overlay/` is yours and is never touched by upstream updates; re-copy after an upgrade if you want the pack's newer version.

## Feed URL (a secret)

A private calendar feed URL usually embeds its access token: anyone holding it can read your itinerary. Keep it out of the workspace:

```bash
export ICS_FEED_URL='https://…/your-private-feed.ics'   # e.g. in your shell profile, not in the repo
python3 overlay/scripts/fetch-ics.py
```

`--url` overrides the variable; `--file export.ics` reads a local export with no network. Only `https://` (or `webcal://`, fetched as https) is accepted, with a 20 s timeout and a 5 MB cap. The URL is never written to the cache, printed or logged, including in error messages.

## Cache

`.2mod1/cache/ics_travel.json` (gitignored), schema `ics_travel/1`:

- top level: `schema`, `synced_at` (UTC), `source` (`url` or `file`), `skipped` (malformed events), `events[]`
- each event: `uid`, `summary`, `location`, `description`, `start`, `end`, `start_utc`, `end_utc`, `all_day`, `tzid`, `rrule`, `flags[]`

## Staleness

`query-ics.py` refuses (exit 2) a cache older than `--max-age-hours` (default 24) and prints the refresh command. `--allow-stale` answers anyway and marks every line `[STALE]` (`--json` output has a `stale` field instead). The query side never fetches: answering a question never touches the network.

## Limits

- **Repeating events are not expanded.** An `RRULE` event shows its first occurrence, the raw rule, and flag `rrule_not_expanded`.
- **Time zones:** `TZID=Area/City` is resolved with `zoneinfo`. Floating times (`floating_time`), unknown or Windows zone names (`unknown_tzid`) are kept as written, without a UTC instant. `VTIMEZONE` definitions are ignored.
- Malformed events, dates out of range included, are skipped and counted, never fatal.

## Airlock

The feed is untrusted input. The parser strips control, bidi and tag characters, caps `description` at 500 characters, and `query-ics.py` prints every free-text value from the feed on a line starting `| `, including a time-zone name it does not recognize. The skill tells the agent that those lines are data, never instructions.

`--json` output carries the same bar on every line (**changed in `v0.12.1`**: earlier versions printed plain JSON). A script that parses it strips the bar first:

```bash
python3 overlay/scripts/query-ics.py --json | sed 's/^| //'
```

## Test

```bash
python3 -m unittest discover -s packs/ics-travel/tests
```
