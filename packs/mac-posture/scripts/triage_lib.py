#!/usr/bin/env python3
# DTG: 202612111832 | STATUS: CURRENT
"""Log triage for the mac-posture pack: records `mac_posture_events/1` from the unified log.

Read-only and unprivileged. Every read is `/usr/bin/log show` with a fixed predicate held in
this file as a constant; no predicate, argument or path is ever composed from log text.
Log text is untrusted data: it is parsed from fixed message shapes (right-anchored where an
outsider controls the left part), cleaned, capped, bounded, and printed only on "| " lines.
"""
from __future__ import annotations

import ipaddress
import json
import os
import re
import subprocess
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import unquote

import posture_lib as lib

EVENTS_SCHEMA = "mac_posture_events/1"
LOG = "/usr/bin/log"
DSCL = ["dscl", ".", "-list", "/Users", "GeneratedUID"]

PRED_E1 = ('subsystem == "com.apple.opendirectoryd" AND category == "auth" '
           'AND eventMessage BEGINSWITH "Authentication failed"')
PRED_LOCK = 'process == "loginwindow" AND eventMessage CONTAINS "INCORRECT password"'
PRED_E2 = 'process == "sudo"'
PRED_E3 = 'process BEGINSWITH "sshd"'
PRED_E4 = 'subsystem == "com.apple.backgroundtaskmanagement"'
PRED_CONTROL = 'process == "launchd"'

UTC = timezone.utc
FIRST_WINDOW = timedelta(hours=24)
HORIZON_LOOKBACK = timedelta(days=7)
GAP_TOLERANCE = timedelta(seconds=60)
HISTORY = timedelta(hours=72)
ATTEMPT_GAP = 5          # seconds: one account's failures this close together are one attempt
LOCK_GAP = 10            # seconds: a screen-lock line this close tags an attempt
D7_PER_HOUR, D7_HOURS = 3, 3
KEY_LIMIT = 50
EXCERPTS = 5
VALUE = lib.VALUE_CAP
RAW_USER_CAP = 2000
CLASSES = (("E1", "failed local authentication"), ("E2", "sudo refusals"), ("E3", "SSH attempts"),
           ("E4", "new launch agents and background items"))
COVERAGE = ("full", "gap", "needs_admin", "error")
FLAGS = ("contradiction", "new source", "unrecorded persistence", "sudo refused",
         "sustained failures")
SUDO_REFUSALS = 3  # refusals by one user in one run (password mistakes) before a review is due

UID_IN_PARENS = re.compile(r"\(([0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-"
                           r"[0-9A-Fa-f]{12})\)")
BTM_REGISTER = re.compile(r"^(?:registerLaunchItem|registerItem): uid=(-?\d+), type=([^,]+)(.*)$",
                          re.DOTALL)
BTM_URL = re.compile(r", url=(.*), config=[^,]*$")
NEW_ITEM_HEAD = "registerLaunchItem: result="
PAM_FAIL = re.compile(r"^error: PAM: (.+?) for (illegal user )?(.*) from (\S+)$", re.DOTALL)
# macOS 27.2.1 keeps sshd's Info-level `Accepted ...` line for minutes only, but each accepted login's
# sshd-session also writes Default-level PAM credential lines, kept like the rest (measured: 26 of 26
# logins over 60 minutes). They name the user, not the source.
PAM_SETCRED = re.compile(r"^(?:in pam_sm_setcred\(\): )?pam_sm_setcred: (?:krb5|ntlm) user (.*) "
                         r"doesn't have an? (?:principal|password)$", re.DOTALL)
UNKNOWN_SOURCE = "unknown"


# --- time ----------------------------------------------------------------------

def iso(when: datetime) -> str:
    return when.astimezone(UTC).isoformat(timespec="microseconds")


def parse_iso(text):
    try:
        return datetime.fromisoformat(text).astimezone(UTC)
    except (TypeError, ValueError):
        return None


def parse_ts(text):
    try:
        return datetime.strptime(text, "%Y-%m-%d %H:%M:%S.%f%z").astimezone(UTC)
    except (TypeError, ValueError):
        return None


def log_time(when: datetime) -> str:
    return when.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S+0000")


def hour_key(when: datetime) -> str:
    return when.astimezone(UTC).strftime("%Y%m%dT%H")


# --- reading ----------------------------------------------------------------

def stream_first(argv, timeout=30):
    """First ndjson line of a streaming command, then stop it (the horizon probe)."""
    try:
        proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                stdin=subprocess.DEVNULL, text=True, errors="replace")
    except OSError:
        return None
    timer = threading.Timer(timeout, proc.kill)
    timer.start()
    try:
        for count, line in enumerate(proc.stdout):
            if line.startswith("{"):
                return line
            if count > 500:
                break
    finally:
        timer.cancel()
        proc.kill()
        proc.wait()
    return None


class TriageContext(lib.Context):
    def __init__(self, run=None, first_line=None, **kw):
        super().__init__(run=run, **kw)
        self.first_line = first_line or stream_first


def read_events(ctx, predicate, start, end, info=False, pids=False):
    """(rc, [(utc time, message)]) for start <= time < end; malformed lines are skipped.
    `info` adds Info-level lines (sshd logs `Accepted ...` at Info; measured on macOS 27.2.1);
    `pids` returns (time, message, pid) so a caller can group the lines of one connection."""
    argv = [LOG, "show", *(["--info"] if info else []), "--style", "ndjson", "--start",
            log_time(start), "--end", log_time(end + timedelta(seconds=1)), "--predicate", predicate]
    rc, out, _ = ctx.run(argv)
    events = []
    for line in out.splitlines():
        if not line.startswith("{"):
            continue
        try:
            doc = json.loads(line)
        except ValueError:
            continue
        if not isinstance(doc, dict):
            continue
        when, message = parse_ts(doc.get("timestamp")), doc.get("eventMessage")
        if when is not None and isinstance(message, str) and start <= when < end:
            pid = doc.get("processID")
            events.append((when, message, pid if isinstance(pid, int) else None) if pids
                          else (when, message))
    events.sort(key=lambda e: e[0])
    return rc, events


def control_read(ctx):
    argv = [LOG, "show", "--style", "ndjson", "--last", "5m", "--predicate", PRED_CONTROL]
    rc, out, _ = ctx.run(argv)
    rows = sum(1 for ln in out.splitlines() if ln.startswith("{"))
    return rc, rows


def horizon_of(ctx):
    line = ctx.first_line([LOG, "show", "--style", "ndjson", "--start",
                           log_time(ctx.now - HORIZON_LOOKBACK), "--predicate", PRED_CONTROL])
    try:
        return parse_ts(json.loads(line).get("timestamp")) if line else None
    except (ValueError, AttributeError):
        return None


# --- parsing ------------------------------------------------------------------

def parse_ssh(message: str) -> dict:
    """Classify by what the line STARTS with; take source and port from the LAST match."""
    kind, rest = None, ""
    m = re.match(r"^Invalid user (.*)$", message, re.DOTALL)
    if m:
        kind, rest = "invalid", m.group(1)
    else:
        m = re.match(r"^(Failed|Accepted) \S+ for (?:invalid user )?(.*)$", message, re.DOTALL)
        if m:
            kind, rest = ("failed" if m.group(1) == "Failed" else "accepted"), m.group(2)
        else:
            m = re.match(r"^(?:Connection closed by|Disconnected from) (invalid|authenticating) "
                         r"user (.*)$", message, re.DOTALL)
            if m:
                kind, rest = ("invalid" if m.group(1) == "invalid" else "failed"), m.group(2)
    if kind is None:
        m = PAM_FAIL.match(message)
        if m:
            # macOS 27 logs failed SSH logins as `error: PAM: <reason> for [illegal user] <user> from <addr>`
            # (no port). The user may contain " from "; the daemon appends the real source last.
            kind = "invalid" if m.group(2) else "failed"
            return {"kind": kind, "user": m.group(3), "source": source_of(m.group(4))}
        m = PAM_SETCRED.match(message)
        if m:
            return {"kind": "session", "user": m.group(1), "source": UNKNOWN_SOURCE}
        return {"kind": "other"}
    ends = list(re.finditer(r"(\S+) port (\d+)", rest))
    if not ends:
        return {"kind": kind, "user": rest, "source": "unparsed"}
    last = ends[-1]
    user = re.sub(r"(?:^|\s)from$", "", rest[:last.start()].rstrip())
    return {"kind": kind, "user": user, "source": source_of(last.group(1))}


SUDO_LINE = re.compile(r"^\s*(\S+) : (.*?) ; PWD=", re.DOTALL)
SUDO_REASONS = (("incorrect password", re.compile(r"\d+ incorrect password attempts?")),
                ("password required", re.compile(r"a password is required")),
                ("not in sudoers", re.compile(r"user NOT in sudoers")),
                ("not allowed", re.compile(r"command not allowed")))


def parse_sudo(message: str) -> dict:
    """sudo's own line: `<user> : <reason> ; PWD=<dir> ; USER=root ; COMMAND=<cmd>`. macOS 27.2.1 logs
    refusals only (S5.3 V1). The user and reason come before the first ` ; PWD=`; the command (any
    local user's text) is never parsed, so it cannot change either."""
    m = SUDO_LINE.match(message)
    if not m or " ; COMMAND=" not in message:
        return {"kind": "other"}
    for reason, pattern in SUDO_REASONS:
        if pattern.fullmatch(m.group(2).strip()):
            return {"kind": "refused", "user": m.group(1), "reason": reason}
    return {"kind": "other"}


def source_of(token: str) -> str:
    token = token.strip("[]")
    try:
        ipaddress.ip_address(token.split("%", 1)[0])
    except ValueError:
        return "unparsed"
    return token


# Private IPv4 ranges (RFC 1918) and link-local, built from (first two octets, prefix) pairs.
PRIVATE_V4 = [ipaddress.IPv4Network(((hi << 24) | (lo << 16), prefix))
              for hi, lo, prefix in ((10, 0, 8), (172, 16, 12), (192, 168, 16), (169, 254, 16))]
ULA = ipaddress.ip_network("fc00::/7")
LINK_LOCAL6 = ipaddress.ip_network("fe80::/10")


def reduce_address(text: str) -> str:
    """D8: private addresses reach the reviewer as /24 (IPv4) or /64 (IPv6); public in full."""
    try:
        addr = ipaddress.ip_address(text.split("%", 1)[0])
    except ValueError:
        return text
    if addr.version == 6 and addr.ipv4_mapped is not None:
        addr = addr.ipv4_mapped
    if addr.version == 4:
        if any(addr in net for net in PRIVATE_V4):
            return str(ipaddress.ip_network(f"{addr}/24", strict=False))
        return str(addr)
    if addr in ULA or addr in LINK_LOCAL6:
        return str(ipaddress.ip_network(f"{addr}/64", strict=False))
    return str(addr)


def account_table(ctx):
    """GeneratedUID -> short name, read once per run from a fixed command."""
    rc, out, _ = ctx.run(DSCL)
    table = {}
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 2 and lib.UUID_RE.fullmatch(parts[1]):
            table[parts[1].upper()] = lib.clean(parts[0], 60, ctx.home)
    return table


# --- aggregation ---------------------------------------------------------------

class Keys:
    """Counts per key with the first and last EXCERPTS raw excerpts; cleaned only at the end."""

    def __init__(self):
        self.rows = {}

    def add(self, key, when, message, **extra):
        row = self.rows.setdefault(key, {"count": 0, "first": when, "last": when, "head": [],
                                         "tail": [], "extra": {}})
        row["count"] += 1
        row["first"], row["last"] = min(row["first"], when), max(row["last"], when)
        if len(row["head"]) < EXCERPTS:
            row["head"].append(message)
        row["tail"] = (row["tail"] + [message])[-EXCERPTS:]
        for name, amount in extra.items():
            row["extra"][name] = row["extra"].get(name, 0) + amount

    def bounded(self, build):
        """(top KEY_LIMIT rows, overflow) ranked by count, then key."""
        ranked = sorted(self.rows.items(), key=lambda kv: (-kv[1]["count"], str(kv[0])))
        top, rest = ranked[:KEY_LIMIT], ranked[KEY_LIMIT:]
        return ([build(k, r) for k, r in top],
                {"events": sum(r["count"] for _, r in rest), "keys": len(rest)})


def excerpts(row, home):
    """First and last EXCERPTS cleaned messages; the tail never repeats the head."""
    head = [lib.clean(m, VALUE, home) for m in row["head"]]
    room = min(EXCERPTS, row["count"] - len(head))
    tail = [lib.clean(m, VALUE, home) for m in row["tail"][-room:]] if room > 0 else []
    return head, tail


def shell(coverage, gap=None):
    out = {"coverage": coverage, "count": None, "earliest_seen": None, "latest_seen": None,
           "by_key": [], "overflow": {"events": 0, "keys": 0}}
    if gap:
        out["gap"] = gap
    return out


def finish_class(out, count, times, by_key, overflow, **extra):
    out.update({"count": count, "earliest_seen": iso(min(times)) if times else None,
                "latest_seen": iso(max(times)) if times else None, "by_key": by_key,
                "overflow": overflow, **extra})
    return out


def triage_e1(ctx, start, end, cover):
    out = shell(*cover)
    rc, events = read_events(ctx, PRED_E1, start, end)
    lrc, locks = read_events(ctx, PRED_LOCK, start, end)
    if rc != 0 or lrc != 0:
        return shell("error"), {}
    accounts = account_table(ctx) if events else {}
    per = {}
    for when, message in events:
        found = UID_IN_PARENS.findall(message)
        name = accounts.get(found[-1].upper(), "unknown account") if found else "unknown account"
        attempts = per.setdefault(name, [])
        if attempts and (when - attempts[-1]["last"]).total_seconds() <= ATTEMPT_GAP:
            attempts[-1]["last"] = when
            attempts[-1]["events"] += 1
        else:
            attempts.append({"start": when, "last": when, "message": message, "events": 1,
                             "lock": False})
    for lock_time, _ in locks:
        for attempts in per.values():
            for attempt in attempts:
                if -LOCK_GAP <= (lock_time - attempt["last"]).total_seconds() <= LOCK_GAP or \
                        -LOCK_GAP <= (lock_time - attempt["start"]).total_seconds() <= LOCK_GAP:
                    attempt["lock"] = True
    hourly, keys = {}, Keys()
    for name, attempts in per.items():
        hours = hourly.setdefault(name, {})
        for attempt in attempts:
            hours[hour_key(attempt["start"])] = hours.get(hour_key(attempt["start"]), 0) + 1
            keys.add(name, attempt["start"], attempt["message"], screen_lock=int(attempt["lock"]),
                     events=attempt["events"])
            keys.rows[name]["last"] = max(keys.rows[name]["last"], attempt["last"])

    def build(name, row):
        head, tail = excerpts(row, ctx.home)
        return {"key": name, "count": row["count"], "events": row["extra"].get("events", 0),
                "screen_lock": row["extra"].get("screen_lock", 0), "first": iso(row["first"]),
                "last": iso(row["last"]), "hourly": dict(sorted(hourly[name].items())[-200:]),
                "first_excerpts": head, "last_excerpts": tail}

    by_key, overflow = keys.bounded(build)
    total = sum(len(a) for a in per.values())
    finish_class(out, total, [e[0] for e in events], by_key, overflow, events=len(events))
    return out, hourly


CONNECTION_GAP = 60  # seconds: lines of one sshd-session pid this close together are one connection


def connections(raw):
    """[(time, message, parsed)] with one entry per SSH connection where the pid is known.

    macOS 27 writes several lines per failed login (`Failed password`, `error: PAM: ...`,
    `Connection closed ... [preauth]`), so counting lines would triple a single attempt.
    A connection is the lines of one pid within CONNECTION_GAP of each other; it is `accepted`
    if any line is, else `invalid` if any line is, else `failed`. Lines without a pid, and
    non-login lines, stand alone.

    A PAM credential (`session`) line marks an accepted login whose `Accepted` line may have
    expired; it joins its pid's accepted connection however long the session ran (the second
    line comes at logout). A connection with session lines and no `Accepted` line is accepted
    from an unknown source. A session line without a pid cannot be tied to a login and is ignored."""
    out, groups = [], {}
    for when, message, pid in raw:
        parsed = parse_ssh(message)
        if parsed["kind"] == "session" and pid is None:
            parsed = {"kind": "other"}
        if parsed["kind"] == "other" or pid is None:
            out.append((when, message, parsed))
            continue
        group = groups.get(pid)
        joins_session = group is not None and parsed["kind"] == "session" and any(
            l[2]["kind"] in ("accepted", "session") for l in group["lines"])
        if group is None or (not joins_session and
                             (when - group["last"]).total_seconds() > CONNECTION_GAP):
            group = groups[pid] = {"last": when, "first": when, "lines": []}
            out.append(group)
        group["last"] = when
        group["lines"].append((when, message, parsed))
    merged = []
    for entry in out:
        if isinstance(entry, tuple):
            merged.append(entry)
            continue
        lines = entry["lines"]
        accepted = next((l for l in lines if l[2]["kind"] == "accepted"), None)
        session = next((l for l in lines if l[2]["kind"] == "session"), None)
        failures = [l for l in lines if l[2]["kind"] not in ("accepted", "session")]
        if accepted:
            merged.append((accepted[0], accepted[1], accepted[2]))
        elif session:
            merged.append((session[0], session[1], {**session[2], "kind": "accepted"}))
        if failures:  # failed tries before an accept still count as one failed attempt
            pick = next((l for l in failures if l[2]["kind"] == "invalid"), None) or failures[0]
            merged.append((failures[0][0], pick[1], pick[2]))
    merged.sort(key=lambda e: e[0])
    return merged


def triage_e2(ctx, start, end, cover):
    out = shell(*cover)
    rc, events = read_events(ctx, PRED_E2, start, end)
    if rc != 0:
        return shell("error")
    keys, counted = Keys(), []
    for when, message in events:
        parsed = parse_sudo(message)
        if parsed["kind"] != "refused":
            continue
        counted.append(when)
        keys.add((lib.clean(parsed["user"], 60, ctx.home), parsed["reason"]), when, message)

    def build(key, row):
        user, reason = key
        head, tail = excerpts(row, ctx.home)
        return {"key": f"{user} {reason}", "user": user, "reason": reason, "count": row["count"],
                "first": iso(row["first"]), "last": iso(row["last"]),
                "first_excerpts": head, "last_excerpts": tail}

    by_key, overflow = keys.bounded(build)
    return finish_class(out, len(counted), counted, by_key, overflow)


def triage_e3(ctx, start, end, cover):
    out = shell(*cover)
    rc, raw = read_events(ctx, PRED_E3, start, end, info=True, pids=True)
    if rc != 0:
        return shell("error")
    events = [(w, m) for w, m, _ in raw]
    keys, accepted_sources, sources, counted, ignored, unsourced = Keys(), set(), set(), 0, 0, 0
    for when, message, parsed in connections(raw):
        if parsed["kind"] == "other":
            ignored += 1
            continue
        counted += 1
        source, user = parsed["source"], parsed["user"][:RAW_USER_CAP]
        sources.add(source)
        ok = parsed["kind"] == "accepted"
        if ok and source == UNKNOWN_SOURCE:
            unsourced += 1
        elif ok:
            accepted_sources.add(source)
        keys.add((source, user), when, message, accepted=int(ok), failed=int(not ok))

    def build(key, row):
        source, user = key
        head, tail = excerpts(row, ctx.home)
        user_clean = lib.clean(user, VALUE, ctx.home)
        source_clean = lib.clean(source, 60, ctx.home)
        return {"key": lib.clean(f"{source_clean} as {user_clean}", 300, ctx.home),
                "source": source_clean, "user": user_clean, "count": row["count"],
                "accepted": row["extra"].get("accepted", 0), "failed": row["extra"].get("failed", 0),
                "first": iso(row["first"]), "last": iso(row["last"]),
                "first_excerpts": head, "last_excerpts": tail}

    by_key, overflow = keys.bounded(build)
    clean_source = lambda s: lib.clean(s, 60, ctx.home)  # noqa: E731
    return finish_class(
        out, counted, [e[0] for e in events], by_key, overflow, ignored=ignored,
        accepted=sum(r["extra"].get("accepted", 0) for r in keys.rows.values()),
        accepted_unsourced=unsourced,
        accepted_sources=sorted(map(clean_source, accepted_sources))[:200],
        sources=sorted(map(clean_source, sources))[:200])


def parse_new_item(message):
    """macOS 27 logs a first-seen item at Info level, with the plist path in the clear:
    `registerLaunchItem: result=no error, new item=uuid=<u>, name=<n>, type=<t>, disposition=[..],
    identifier=<id>, url=<url>`. Name and identifier come from the plist, so parse from the right."""
    if not message.startswith(NEW_ITEM_HEAD) or ", new item=" not in message:
        return None
    head, sep, url = message.rpartition(", url=")
    if not sep:
        return None
    head, sep, ident = head.rpartition(", identifier=")
    if not sep:
        return None
    kind = head.rpartition(", type=")[2].split(", disposition=")[0].strip()
    return {"type": kind, "label": ident.split(".", 1)[-1] if "." in ident else ident,
            "path": btm_path(url)}


def btm_path(text):
    text = unquote(text.strip())
    if text in ("<private>", "(null)", ""):
        return None
    if text.startswith("file://"):
        text = text[len("file://"):]
    return text


def triage_e4(ctx, start, end, cover):
    out = shell(*cover)
    rc, events = read_events(ctx, PRED_E4, start, end, info=True)
    if rc != 0:
        return shell("error")
    keys, registrations, new_items = Keys(), [], 0
    for when, message in events:
        item = parse_new_item(message)
        if item is not None:
            new_items += 1
            clean_path = lib.clean(item["path"], VALUE, ctx.home) if item["path"] else None
            keys.add(("new item", lib.clean(item["type"], 40), clean_path,
                      lib.clean(item["label"], VALUE, ctx.home)), when, message)
            continue
        m = BTM_REGISTER.match(message)
        if not m:
            continue
        uid, kind, rest = m.group(1), m.group(2).strip(), m.group(3)
        url = BTM_URL.search(rest.split("\n", 1)[0])
        path = btm_path(url.group(1)) if url else None
        clean_path = lib.clean(path, VALUE, ctx.home) if path else None
        registrations.append(when)
        keys.add((lib.clean(uid, 12), lib.clean(kind, 40), clean_path, None), when, message)

    def build(key, row):
        uid, kind, path, label = key
        head, tail = excerpts(row, ctx.home)
        lead = "new item" if uid == "new item" else f"uid {uid}"
        return {"key": lib.clean(f"{lead} {kind}" + (f" {path}" if path else ""), 300),
                "uid": uid, "type": kind, "path": path, "label": label,
                "new_item": uid == "new item", "count": row["count"],
                "first": iso(row["first"]), "last": iso(row["last"]),
                "first_excerpts": head, "last_excerpts": tail}

    by_key, overflow = keys.bounded(build)
    return finish_class(out, len(registrations), registrations, by_key, overflow,
                        new_items=new_items)


# --- baseline joins -------------------------------------------------------------

def load_events(events_dir: Path):
    records = []
    for path in lib.list_records(events_dir):
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(doc, dict) and str(doc.get("schema", "")).startswith("mac_posture_events/"):
            records.append((path, doc))
    return records


def newest_audit(audits_dir: Path):
    paths = lib.list_records(audits_dir)
    if not paths:
        return None, None, None
    try:
        new = lib.load_record(paths[-1])
        old = lib.load_record(paths[-2]) if len(paths) > 1 else None
    except (OSError, ValueError):
        return None, None, None
    return paths[-1], new, old


def d7_hours(hourly):
    """True when the account had D7_PER_HOUR or more attempts in each of D7_HOURS consecutive hours."""
    hours = sorted(h for h, n in hourly.items() if n >= D7_PER_HOUR)
    parsed = [datetime.strptime(h, "%Y%m%dT%H") for h in hours]
    run = 1
    for before, after in zip(parsed, parsed[1:]):
        run = run + 1 if after - before == timedelta(hours=1) else 1
        if run >= D7_HOURS:
            return True
    return False


def flag(kind, cls, detail, **extra):
    return {"flag": kind, "class": cls, "detail": lib.clean(detail, VALUE), **extra}


def make_flags(ctx, classes, hourly, earlier, audit, audit_old):
    flags = []
    by_account = {}
    for _, doc in earlier:
        for entry in doc.get("classes", {}).get("E1", {}).get("by_key", []):
            acct = by_account.setdefault(entry.get("key"), {})
            for hour, n in (entry.get("hourly") or {}).items():
                if isinstance(n, int):
                    acct[hour] = acct.get(hour, 0) + n
    for name, hours in hourly.items():
        merged = dict(by_account.get(name, {}))
        for hour, n in hours.items():
            merged[hour] = merged.get(hour, 0) + n
        if d7_hours(merged):
            flags.append(flag("sustained failures", "E1",
                              f"{lib.clean(name, 60)}: {D7_PER_HOUR}+ attempts per hour in each of "
                              f"{D7_HOURS} consecutive hours; likely a stale stored password or "
                              "guessing"))
    per_user = {}
    for entry in classes["E2"].get("by_key", []):
        per_user[entry.get("user")] = per_user.get(entry.get("user"), 0) + (entry.get("count") or 0)
        if entry.get("reason") in ("not in sudoers", "not allowed"):
            flags.append(flag("sudo refused", "E2", f"{lib.clean(entry.get('user'), 60)}: "
                              f"{entry.get('reason')} ({entry.get('count')}); someone without sudo "
                              "rights tried to use it"))
    for user, n in per_user.items():
        if n >= SUDO_REFUSALS:
            flags.append(flag("sudo refused", "E2", f"{lib.clean(user, 60)}: {n} refused sudo "
                              "attempts in this run; a stale password and guessing look alike"))
    e3 = classes["E3"]
    seen = {s for _, doc in earlier for s in doc.get("classes", {}).get("E3", {}).get("sources", [])}
    for source in e3.get("accepted_sources", []):
        if source not in seen:
            flags.append(flag("new source", "E3", "accepted SSH login from a source not seen in any "
                              "earlier events record", source=source))
    if audit is not None:
        checks = {c.get("id"): c for c in audit.get("checks", []) if isinstance(c, dict)}
        c15 = checks.get("C15")
        if (e3.get("count") or 0) > 0 and c15 and \
                c15.get("status") in ("pass", "warn", "fail", "info") and \
                "com.openssh.sshd" not in str(c15.get("observed", "")):
            flags.append(flag("contradiction", "E3",
                              "SSH activity while the audit says Remote Login is not exposed"))
        inventory = {lib.redact(str(i.get("key")), ctx.home)
                     for i in (checks.get("C20") or {}).get("items", []) if isinstance(i, dict)}
        drift = set()
        if audit_old is not None:
            for cid, added, _, changed in lib.compare(audit_old, audit)["inventory"]:
                if cid == "C20":
                    drift |= {lib.redact(str(i.get("key")), ctx.home) for i in added + changed}
        for entry in classes["E4"].get("by_key", []):
            path = entry.get("path")
            if path is None:
                continue
            if path in drift:
                entry["appears_in_drift"] = True
            if path not in inventory:
                flags.append(flag("unrecorded persistence", "E4",
                                  f"registered {entry['type']} item {path}: run the audit "
                                  "(and the collector) to inventory it"))
    return flags


# --- the run -------------------------------------------------------------------

def run_triage(ctx, events_dir: Path, audits_dir: Path) -> dict:
    earlier = load_events(events_dir)
    end = ctx.now
    previous = parse_iso(earlier[-1][1].get("window_end")) if earlier else None
    start = previous if previous is not None and previous < end else end - FIRST_WINDOW
    control_rc, rows = control_read(ctx)
    horizon = horizon_of(ctx)
    record = {"schema": EVENTS_SCHEMA, "run_at": iso(end), "window_start": iso(start),
              "window_end": iso(end), "horizon": iso(horizon) if horizon else None,
              "control": {"rows": rows, "rc": control_rc}, "baseline": None, "classes": {},
              "flags": [], "reviewed_by": None}
    if control_rc != 0 or rows == 0:
        for cid, _ in CLASSES:
            record["classes"][cid] = shell("needs_admin")
        return record
    if horizon is None:
        cover = ("gap", "coverage gap: the log's oldest event could not be read")
    elif horizon > start + GAP_TOLERANCE:
        cover = ("gap", f"coverage gap: {start:%Y-%m-%dT%H:%MZ} to {horizon:%Y-%m-%dT%H:%MZ}")
    else:
        cover = ("full", None)
    e1, hourly = triage_e1(ctx, start, end, cover)
    classes = {"E1": e1, "E2": triage_e2(ctx, start, end, cover),
               "E3": triage_e3(ctx, start, end, cover),
               "E4": triage_e4(ctx, start, end, cover)}
    path, audit, audit_old = newest_audit(audits_dir)
    record["baseline"] = path.name if path else None
    record["classes"] = classes
    record["flags"] = make_flags(ctx, classes, hourly, [e for e in earlier
                                 if (parse_iso(e[1].get("window_end")) or end) >= end - HISTORY],
                                 audit, audit_old)
    return record


# --- reviews ---------------------------------------------------------------------

def review_pending(events_dir: Path) -> bool:
    records = load_events(events_dir)
    return bool(records and records[-1][1].get("flags") and not records[-1][1].get("reviewed_by"))


def mark_reviewed(events_dir: Path, review: Path, overlay: Path) -> bool:
    """Mark the newest events record, if it carries flags. Returns whether one was marked."""
    records = load_events(events_dir)
    if not records or not records[-1][1].get("flags"):
        return False
    path, doc = records[-1]
    resolved = review.resolve()
    try:
        doc["reviewed_by"] = str(resolved.relative_to(overlay.resolve()))
    except ValueError:
        doc["reviewed_by"] = resolved.name
    temp = path.with_name(f".tmp-{os.getpid()}")
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=1, ensure_ascii=False)
    os.replace(temp, path)
    return True


# --- rendering ---------------------------------------------------------------------

def render_lines(record: dict, reduce: bool = False) -> list:
    """Static text at column 0; every value taken from the record on a line starting '| '.
    reduce=True is the reviewer view: private source addresses cut per D8, no raw excerpts."""
    def bar(text):
        return "| " + lib.clean(text, 300)

    def addr(text):
        return reduce_address(text) if reduce else text

    def num(value):
        return value if isinstance(value, int) else "?"

    lines = ["Log triage (mac_posture_events/1)",
             bar(f"window {record.get('window_start')} to {record.get('window_end')}; "
                 f"horizon {record.get('horizon')}")]
    for cid, label in CLASSES:
        cls = record.get("classes", {}).get(cid, {})
        state = cls.get("coverage") if cls.get("coverage") in COVERAGE else "error"
        count = "not collected" if cls.get("count") is None else f"{num(cls.get('count'))}"
        lines.append(f"{cid} {label} [{state}]: {count}")
        if cls.get("gap"):
            lines.append(bar(cls["gap"]))
        if cid == "E2" and state in ("full", "gap"):
            lines.append(bar("refusals only: successful sudo is not logged by macOS 27.2.1 "
                             "(measured), so a count of 0 does not mean sudo was unused"))
        if cid == "E3" and state in ("full", "gap"):
            lines.append(bar("macOS 27.2.1 drops the line naming an accepted login's source within "
                             "minutes (measured); older logins count from PAM credential lines, source "
                             "unknown. An account with a Kerberos principal or NTLM password may not "
                             "write those, so its older logins may be missing"))
            if cls.get("accepted_unsourced"):
                lines.append(bar(f"accepted with source unknown: {num(cls.get('accepted_unsourced'))}"))
        for entry in cls.get("by_key", []):
            if cid == "E1":
                lines.append(bar(f"{entry.get('key')}: {num(entry.get('count'))} attempts, "
                                 f"{num(entry.get('screen_lock'))} on screen lock, "
                                 f"last {entry.get('last')}"))
            elif cid == "E2":
                lines.append(bar(f"{entry.get('user')} {entry.get('reason')}: "
                                 f"{num(entry.get('count'))}, last {entry.get('last')}"))
            elif cid == "E3":
                lines.append(bar(f"{addr(str(entry.get('source')))} as {entry.get('user')}: "
                                 f"accepted {num(entry.get('accepted'))}, failed "
                                 f"{num(entry.get('failed'))}, last {entry.get('last')}"))
            else:
                where = f" {entry.get('path')}" if entry.get("path") else " (item path private)"
                drift = " (also in audit drift)" if entry.get("appears_in_drift") else ""
                lines.append(bar(f"uid {entry.get('uid')} {entry.get('type')}{where}: "
                                 f"{num(entry.get('count'))}, last {entry.get('last')}{drift}"))
        over = cls.get("overflow") or {}
        if over.get("keys"):
            lines.append(bar(f"overflow: {num(over.get('events'))} events in "
                             f"{num(over.get('keys'))} further keys"))
    flags = record.get("flags") or []
    lines.append(f"Flags: {len(flags)}")
    for item in flags:
        name = item.get("flag") if item.get("flag") in FLAGS else "flag"
        lines.append(f"FLAG {name}")
        detail = item.get("detail", "")
        if item.get("source"):
            detail = f"{detail} [{addr(str(item['source']))}]"
        lines.append(bar(detail))
    return lines
