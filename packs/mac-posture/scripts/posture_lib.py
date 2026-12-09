#!/usr/bin/env python3
# DTG: 202612091552 | STATUS: CURRENT
"""Checks, parsers, sanitizer, records and drift for the mac-posture pack (`mac_posture/1`).

Read-only by construction: every command here queries state; none changes it.
Command output is untrusted data. It is sanitized before it enters a record, and
every command-derived value is printed on a line starting "| ".
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import plistlib
import re
import stat
import subprocess
import sys
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCHEMA = "mac_posture/1"
ADMIN_SCHEMA = "mac_posture_admin/1"
RECORD_NAME_RE = re.compile(r"^\d{8}T\d{6}Z\.json$")
ADMIN_NAME = "admin.json"
ADMIN_MAX_AGE = timedelta(days=7)
VALUE_CAP = 200
EXCERPT_CAP = 300
ITEM_CAP = 1000
FW = "/usr/libexec/ApplicationFirewall/socketfilterfw"
INVENTORY_IDS = ("C16", "C17", "C19", "C20", "C21", "A02", "A03", "A05", "A06")
REVIEW_INVENTORY_IDS = ("C17", "C19", "C20", "C21", "A06")

UUID_RE = re.compile(r"[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}")
ECID_RE = re.compile(r"0x[0-9A-Fa-f]{12,}|\bECID\b\s*[:=]?\s*[0-9A-Fa-f]{8,}")
HOME_RE = re.compile(r"/Users/(?!Shared(?:/|\b))[^/\s\"';]+")


# --- sanitizing --------------------------------------------------------------

def redact(text: str, home: str = "") -> str:
    if home and home != "/":
        text = text.replace(home, "~")
    text = HOME_RE.sub("~", text)
    text = re.sub(r"for user '[^']*'", "for user '<user>'", text)
    return ECID_RE.sub("<id>", UUID_RE.sub("<uuid>", text))


def clean(value, cap: int = VALUE_CAP, home: str = "") -> str:
    """Drop Cf (bidi, tag characters) and turn Cc/Zl/Zp/Cs into spaces, redact, cap."""
    out = []
    for ch in str(value if value is not None else ""):
        cat = unicodedata.category(ch)
        if cat == "Cf":
            continue
        out.append(" " if cat in ("Cc", "Zl", "Zp", "Cs") else ch)
    text = redact("".join(out), home).strip()
    return text if len(text) <= cap else text[: cap - 1] + "…"


def digest(*parts) -> str:
    return hashlib.sha256("\x00".join(str(p) for p in parts).encode("utf-8", "replace")).hexdigest()


# --- command execution -------------------------------------------------------

def run_command(argv, timeout: int = 60):
    """(rc, stdout, stderr). rc is None when the command could not run."""
    try:
        proc = subprocess.run(argv, capture_output=True, timeout=timeout, stdin=subprocess.DEVNULL,
                              env={**os.environ, "LANG": "C", "LC_ALL": "C"})
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, "", type(exc).__name__
    return (proc.returncode,
            proc.stdout.decode("utf-8", "replace"),
            proc.stderr.decode("utf-8", "replace"))


class Context:
    def __init__(self, run=None, home=None, now=None, check_updates=False,
                 launch_dirs=None, managed_dir="/Library/Managed Preferences"):
        self.run = run or run_command
        self.home = str(home or Path.home())
        self.now = now or datetime.now(timezone.utc)
        self.check_updates = check_updates
        self.launch_dirs = launch_dirs or [
            Path("/Library/LaunchAgents"), Path("/Library/LaunchDaemons"),
            Path(self.home) / "Library" / "LaunchAgents"]
        self.managed_dir = Path(managed_dir)


def result(status, observed, rc=0, argv=None, raw="", items=None):
    return {"status": status, "observed": observed, "rc": rc, "argv": argv or [],
            "excerpt": raw, "items": items}


def ran(ctx, argv):
    rc, out, err = ctx.run(argv)
    return rc, out, err, (out + ("\n" + err if err.strip() else "")).strip()


def failed(argv, rc, raw, what="command could not run"):
    return result("error" if rc is None else "unreadable",
                  what if rc is None else "output not recognized", rc, argv, raw)


# --- simple text checks ------------------------------------------------------

def text_check(argv, rules):
    """rules: [(regex, status, observed)]; first match wins. Exit codes never decide."""
    def check(ctx):
        rc, _, _, raw = ran(ctx, argv)
        for pattern, status, observed in rules:
            if re.search(pattern, raw, re.IGNORECASE):
                return result(status, observed, rc, argv, raw)
        return failed(argv, rc, raw)
    return check


def read_default(ctx, domain, key, current_host=False):
    """(state, value, rc, argv, raw); state is value | absent | error. MDM value wins."""
    base = ["defaults"] + (["-currentHost"] if current_host else []) + ["read"]
    managed = ctx.managed_dir / (Path(domain).name + ".plist")
    domains = ([str(managed)[:-len(".plist")]] if managed.is_file() else []) + [domain]
    for dom in domains:
        argv = base + [dom, key]
        rc, out, err, raw = ran(ctx, argv)
        if rc == 0:
            return "value", out.strip(), rc, argv, raw
    if rc is not None and re.search(r"could not find|does not exist", err + out, re.IGNORECASE):
        return "absent", None, rc, argv, raw
    return "error", None, rc, argv, raw


def default_check(domain, key, judge, current_host=False):
    """judge(value or None) -> (status, observed)."""
    def check(ctx):
        state, value, rc, argv, raw = read_default(ctx, domain, key, current_host)
        if state == "error":
            return failed(argv, rc, raw)
        status, observed = judge(value)
        return result(status, observed, rc, argv, raw)
    return check


def info_version(value):
    return "info", value or "absent"


def check_auto_updates(ctx):
    domain = "/Library/Preferences/com.apple.SoftwareUpdate"
    values, argvs = {}, []
    for key in ("AutomaticCheckEnabled", "AutomaticDownload", "CriticalUpdateInstall",
                "ConfigDataInstall", "AutomaticallyInstallMacOSUpdates"):
        state, value, rc, argv, raw = read_default(ctx, domain, key)
        if state == "error":
            return failed(argv, rc, raw)
        values[key] = value if state == "value" else "absent"
        argvs = argv
    observed = ", ".join(f"{k}={v}" for k, v in values.items())
    if "0" in values.values():
        status = "warn"
    elif "absent" in values.values():
        status = "info"
    else:
        status = "pass"
    return result(status, observed, 0, argvs[:-1] + ["<key>"], observed)


def check_pending_updates(ctx):
    if ctx.check_updates:
        argv = ["softwareupdate", "--list"]
        rc, _, _, raw = ran(ctx, argv)
        names = re.findall(r"^\s*\* Label:\s*(.+)$", raw, re.MULTILINE)
        if names:
            return result("warn", "pending: " + "; ".join(names), rc, argv, raw)
        if "No new software available" in raw:
            return result("pass", "none pending (online check)", rc, argv, raw)
        return failed(argv, rc, raw)
    state, value, rc, argv, raw = read_default(
        ctx, "/Library/Preferences/com.apple.SoftwareUpdate", "RecommendedUpdates")
    if state == "error":
        return failed(argv, rc, raw)
    if state == "absent":
        return result("info", "absent", rc, argv, raw)
    if re.fullmatch(r"\(\s*\)", value):
        return result("pass", "none pending", rc, argv, raw)
    names = re.findall(r'"Display Name"\s*=\s*"?(.*?)"?;', value)
    count = value.count("{")
    return result("warn", "pending: " + ("; ".join(names) or f"{count} entries"), rc, argv, raw)


def check_history(ctx):
    argv = ["softwareupdate", "--history"]
    rc, out, _, raw = ran(ctx, argv)
    if rc != 0:
        return failed(argv, rc, raw)
    newest = None
    for line in out.splitlines():
        m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4}),", line)
        if not m:
            continue
        first, second, year = (int(g) for g in m.groups())
        month, day = (second, first) if first > 12 else (first, second)
        try:
            when = datetime(year, month, day, tzinfo=timezone.utc)
        except ValueError:
            continue
        if newest is None or when > newest[0]:
            newest = (when, re.split(r"\s{2,}", line.strip())[0])
    if newest is None:
        return result("info", "no dated entries", rc, argv, "")
    status = "warn" if ctx.now - newest[0] > timedelta(days=30) else "info"
    return result(status, f"newest install {newest[0]:%Y-%m-%d}: {newest[1]}", rc, argv, "")


def check_screen_lock(ctx):
    argv = ["sysadminctl", "-screenLock", "status"]
    rc, _, _, raw = ran(ctx, argv)  # the answer arrives on stderr
    if re.search(r"screenLock is off", raw, re.IGNORECASE):
        return result("fail", "off", rc, argv, "screenLock is off")
    if re.search(r"delay is immediate", raw, re.IGNORECASE):
        return result("pass", "immediate", rc, argv, "screenLock delay is immediate")
    m = re.search(r"delay is (\d+(?:\.\d+)?)", raw, re.IGNORECASE)
    if m:
        seconds = float(m.group(1))
        return result("pass" if seconds <= 5 else "warn", f"{seconds:g} s", rc, argv,
                      f"screenLock delay is {seconds:g}")
    return failed(argv, rc, raw)


def check_idle_time(ctx):
    state, value, rc, argv, raw = read_default(ctx, "com.apple.screensaver", "idleTime", True)
    if state == "error":
        return failed(argv, rc, raw)
    pm = ["pmset", "-g"]
    prc, out, _, praw = ran(ctx, pm)
    m = re.search(r"^\s*displaysleep\s+(\d+)", out, re.MULTILINE)
    if not m:
        return failed(pm, prc, praw)
    saver = int(value) / 60 if state == "value" and value.isdigit() else 0
    display = int(m.group(1))
    observed = f"screen saver {saver:g} min, display sleep {display} min"
    live = [v for v in (saver, display) if v > 0]
    status = "fail" if not live else ("warn" if min(live) > 10 else "pass")
    return result(status, observed, prc, pm, observed)


def check_sharing(ctx):
    argv = ["launchctl", "print-disabled", "system"]
    rc, out, _, raw = ran(ctx, argv)
    if "disabled services" not in out:
        return failed(argv, rc, raw)
    enabled = []
    for label in ("com.openssh.sshd", "com.apple.screensharing", "com.apple.smbd",
                  "com.apple.ftpd", "com.apple.tftpd"):
        m = re.search(rf'"{re.escape(label)}"\s*=>\s*(\w+)', out)
        if m and m.group(1) in ("enabled", "false"):
            enabled.append(label)
    if enabled:
        return result("warn", "exposed (confirm intended): " + ", ".join(enabled), rc, argv, "")
    return result("pass", "no listed sharing service enabled", rc, argv, "")


def check_remote_management(ctx):
    argv = ["pgrep", "-x", "ARDAgent"]
    rc, _, _, raw = ran(ctx, argv)
    if rc == 0:
        return result("warn", "ARDAgent is running (confirm intended)", rc, argv, "")
    if rc == 1:
        return result("pass", "ARDAgent is not running", rc, argv, "")
    return failed(argv, rc, raw)


# --- inventories -------------------------------------------------------------

def item(key, detail="", sha=None, home=""):
    key = clean(key, VALUE_CAP, home)
    detail = clean(detail, VALUE_CAP, home)
    return {"key": key, "detail": detail, "hash": sha or digest(key, detail)}


def unique(items):
    """Sorted, capped, one entry per (key, hash); same key with another hash gets #n."""
    seen, out = {}, []
    for it in sorted(items, key=lambda i: (i["key"], i["hash"] or "")):
        hashes = seen.setdefault(it["key"], [])
        if it["hash"] in hashes:
            continue
        hashes.append(it["hash"])
        if len(hashes) > 1:
            it = {**it, "key": f"{it['key']} #{len(hashes)}"}
        out.append(it)
    return out[:ITEM_CAP]


def inventory(items, rc, argv, noun):
    items = unique(items)
    return result("info", f"{len(items)} {noun}", rc, argv, "", items)


def parse_listeners(out, home=""):
    items = []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 9 and parts[-1] == "(LISTEN)":
            items.append(item(f"{parts[0]} {parts[-2]}", home=home))
    return items


def check_listeners(ctx):
    argv = ["lsof", "-nP", "-iTCP", "-sTCP:LISTEN"]
    rc, out, err, raw = ran(ctx, argv)
    if rc is None or (rc != 0 and (out.strip() or err.strip())):
        return failed(argv, rc, raw)
    return inventory(parse_listeners(out, ctx.home), rc, argv, "listening sockets (own processes)")


def check_admins(ctx):
    argv = ["dscl", ".", "-read", "/Groups/admin", "GroupMembership"]
    rc, out, _, raw = ran(ctx, argv)
    if not out.startswith("GroupMembership:"):
        return failed(argv, rc, raw)
    names = out.split(":", 1)[1].split()
    return inventory([item(n, home=ctx.home) for n in names], rc, argv, "admin group members")


def parse_profiles(out, home=""):
    ids = re.findall(r"profileIdentifier:\s*(.+?)\s*$", out, re.MULTILINE)
    return [item(i, home=home) for i in ids]


def check_user_profiles(ctx):
    argv = ["profiles", "list"]
    rc, out, _, raw = ran(ctx, argv)
    items = parse_profiles(out, ctx.home)
    if not items and not re.search(r"no configuration profiles", raw, re.IGNORECASE):
        return failed(argv, rc, raw)
    return inventory(items, rc, argv, "user configuration profiles")


def check_enrollment(ctx):
    argv = ["profiles", "status", "-type", "enrollment"]
    rc, out, _, raw = ran(ctx, argv)
    lines = [ln.strip() for ln in out.splitlines() if re.match(r"\s*(Enrolled via DEP|MDM)", ln)]
    if not lines:
        return failed(argv, rc, raw)
    return result("info", "; ".join(lines), rc, argv, "")


def check_persistence(ctx):
    items, unreadable = [], 0
    for folder in ctx.launch_dirs:
        try:
            names = sorted(os.listdir(folder))
        except FileNotFoundError:
            continue
        except OSError:
            items.append(item(str(folder), "unreadable", home=ctx.home))
            unreadable += 1
            continue
        for name in names:
            if not name.endswith(".plist"):
                continue
            path = Path(folder) / name
            try:
                if not stat.S_ISREG(path.stat().st_mode):
                    raise OSError("not a regular file")
                with open(path, "rb") as fh:
                    data = fh.read(2_000_000)
            except OSError:
                items.append(item(str(path), "unreadable", home=ctx.home))
                unreadable += 1
                continue
            try:
                doc = plistlib.loads(data)
                program = doc.get("Program") or (doc.get("ProgramArguments") or [""])[0]
                detail = f"label={doc.get('Label', '')} program={program}"
            except Exception:  # a malformed plist is still inventory
                detail = "unparsed plist"
            items.append(item(str(path), detail, hashlib.sha256(data).hexdigest(), ctx.home))
    out = inventory(items, 0, [], "launch agent and daemon plists")
    if unreadable:
        out["observed"] += f" ({unreadable} unreadable)"
    return out


def parse_btm(out, home=""):
    items, uid, fields = [], "?", None

    def flush():
        if fields:
            ident = fields.get("Identifier") or fields.get("Name") or "?"
            wanted = [fields.get(k, "") for k in
                      ("Name", "Type", "Disposition", "URL", "Executable Path", "Team Identifier")]
            detail = f"{fields.get('Name', '')} {fields.get('Disposition', '')}"
            items.append(item(f"uid {uid} {ident}", detail, digest(*wanted), home))

    for line in out.splitlines():
        head = re.match(r"\s*Records for UID (-?\d+)", line)
        if head or re.match(r"^ ?#\d+:\s*$", line):
            flush()
            fields = None if head else {}
            if head:
                uid = head.group(1)
            continue
        m = re.match(r"^\s+([A-Z][A-Za-z ]+):\s?(.*)$", line)
        if m and fields is not None:
            fields.setdefault(m.group(1), m.group(2).strip())
    flush()
    return items


def check_background_items(ctx):
    """Never runs `sfltool dumpbtm`: unprivileged, it raises a macOS admin dialog each call.
    The sudo collector gathers the same data as A06."""
    return result("needs_admin", "collected only by the sudo collector (A06)", None, [], "", [])


def check_os_version(ctx):
    argv = ["sw_vers"]
    rc, out, _, raw = ran(ctx, argv)
    fields = dict(re.findall(r"^(\w+):\s*(\S+)", out, re.MULTILINE))
    if "ProductVersion" not in fields:
        return failed(argv, rc, raw)
    return result("info", f"{fields['ProductVersion']} ({fields.get('BuildVersion', '?')})",
                  rc, argv, "")


# --- check table -------------------------------------------------------------

_SU = "System Settings > General > Software Update > Automatic updates (i)"
_LOCK = "System Settings > Lock Screen"
_SHARE = "System Settings > General > Sharing"
_XPROTECT = "/Library/Apple/System/Library/CoreServices/XProtect"

# (id, title, remediation, check)
CHECKS = [
    ("C01", "Application firewall", "System Settings > Network > Firewall",
     text_check([FW, "--getglobalstate"], [
         (r"State = [12]\b", "pass", "enabled"), (r"State = 0\b", "fail", "disabled"),
         (r"\bdisabled\b", "fail", "disabled"), (r"\benabled\b", "pass", "enabled")])),
    ("C02", "Firewall stealth mode", "System Settings > Network > Firewall > Options",
     text_check([FW, "--getstealthmode"], [
         (r"\bis off\b|\bdisabled\b", "warn", "off"), (r"\bis on\b|\benabled\b", "pass", "on")])),
    ("C03", "Firewall block-all", "System Settings > Network > Firewall > Options",
     text_check([FW, "--getblockall"], [
         (r"\bdisabled\b|\bDISABLED\b", "info", "off"), (r"\benabled\b|block all", "info", "on")])),
    ("C04", "FileVault", "System Settings > Privacy & Security > FileVault",
     text_check(["fdesetup", "status"], [
         (r"in progress", "warn", "conversion in progress"),
         (r"FileVault is On", "pass", "on"), (r"FileVault is Off", "fail", "off")])),
    ("C05", "System Integrity Protection", "From macOS Recovery: csrutil enable",
     text_check(["csrutil", "status"], [
         (r"status:\s*enabled\.", "pass", "enabled"), (r"status:", "fail", "not fully enabled")])),
    ("C24", "Sealed system volume", "Reinstall macOS or re-seal from macOS Recovery",
     text_check(["csrutil", "authenticated-root", "status"], [
         (r"status:\s*enabled", "pass", "enabled"), (r"status:", "fail", "not enabled")])),
    ("C06", "Gatekeeper", "System Settings > Privacy & Security > Security",
     text_check(["spctl", "--status"], [
         (r"assessments enabled", "pass", "enabled"),
         (r"assessments disabled", "fail", "disabled")])),
    ("C07", "Automatic macOS updates", _SU, check_auto_updates),
    ("C08", "App Store auto-update", "App Store > Settings > Automatic Updates",
     default_check("/Library/Preferences/com.apple.commerce", "AutoUpdate",
                   lambda v: ("info", "absent") if v is None
                   else (("pass", "on") if v == "1" else ("warn", "off")))),
    ("C26", "Pending software updates", "System Settings > General > Software Update",
     check_pending_updates),
    ("C09", "XProtect definitions version", _SU,
     default_check(_XPROTECT + ".bundle/Contents/Info.plist", "CFBundleShortVersionString",
                   info_version)),
    ("C25", "XProtect Remediator version", _SU,
     default_check(_XPROTECT + ".app/Contents/Info.plist", "CFBundleShortVersionString",
                   info_version)),
    ("C10", "Last software install", "System Settings > General > Software Update", check_history),
    ("C11", "Automatic login", "System Settings > Users & Groups > Automatically log in",
     default_check("/Library/Preferences/com.apple.loginwindow", "autoLoginUser",
                   lambda v: ("pass", "off") if v is None else ("fail", "on"))),
    ("C12", "Guest account", "System Settings > Users & Groups > Guest User",
     default_check("/Library/Preferences/com.apple.loginwindow", "GuestEnabled",
                   lambda v: ("fail", "on") if v == "1" else ("pass", "off"))),
    ("C13", "Password required on wake", _LOCK, check_screen_lock),
    ("C14", "Idle time before lock", _LOCK, check_idle_time),
    ("C15", "Network sharing services", _SHARE, check_sharing),
    ("C28", "Remote Management", _SHARE + " > Remote Management", check_remote_management),
    ("C27", "AirDrop discoverability", "System Settings > General > AirDrop & Handoff",
     default_check("com.apple.sharingd", "DiscoverableMode",
                   lambda v: ("info", "absent") if v is None
                   else ("warn" if v == "Everyone" else
                         ("pass" if v in ("Off", "Contacts Only") else "info"), v))),
    ("C16", "Listening TCP sockets", "Quit or reconfigure the listening app", check_listeners),
    ("C17", "Admin group members", "System Settings > Users & Groups", check_admins),
    ("C18", "MDM enrollment", "System Settings > General > Device Management", check_enrollment),
    ("C19", "User configuration profiles", "System Settings > General > Device Management",
     check_user_profiles),
    ("C20", "Launch agents and daemons", "Inspect the plist; KnockKnock gives a deeper scan",
     check_persistence),
    ("C21", "Background items", "System Settings > General > Login Items & Extensions",
     check_background_items),
    ("C22", "Lockdown Mode", "System Settings > Privacy & Security > Lockdown Mode",
     default_check(".GlobalPreferences", "LDMGlobalEnabled",
                   lambda v: ("info", "absent" if v is None else ("on" if v == "1" else "off")))),
    ("C23", "macOS version", "System Settings > General > Software Update", check_os_version),
]

ADMIN_CHECKS = [
    ("A01", "Boot security policy", "macOS Recovery > Startup Security Utility"),
    ("A02", "Listening sockets, all processes", "Quit or reconfigure the listening service"),
    ("A03", "System configuration profiles", "System Settings > General > Device Management"),
    ("A04", "FileVault user list", "System Settings > Privacy & Security > FileVault"),
    ("A05", "Passwordless sudo grants", "sudo visudo (remove NOPASSWD entries you did not intend)"),
    ("A06", "Background items, all users", "System Settings > General > Login Items & Extensions"),
]

TITLES = {c[0]: c[1] for c in CHECKS}
TITLES.update({c[0]: c[1] for c in ADMIN_CHECKS})


def finish(cid, title, remediation, res, home):
    out = {"id": cid, "title": title,
           "argv": [clean(a, VALUE_CAP, home) for a in res["argv"]],
           "rc": res["rc"], "status": res["status"],
           "observed": clean(res["observed"], VALUE_CAP, home),
           "excerpt": clean(res["excerpt"], EXCERPT_CAP, home),
           "remediation": remediation}
    if res["items"] is not None:
        out["items"] = res["items"]
    return out


def read_admin(records_dir: Path, now: datetime):
    """(admin doc or None, admin_file header, reason)."""
    path = records_dir / ADMIN_NAME
    try:
        if path.is_symlink():
            return None, None, "admin file is a symlink; ignored"
        doc = json.loads(path.read_text(encoding="utf-8"))
        collected = datetime.fromisoformat(doc["collected_at"])
        if doc.get("schema") != ADMIN_SCHEMA:
            return None, None, "admin file schema not recognized"
        age = now - collected
    except FileNotFoundError:
        return None, None, "not collected"
    except (OSError, ValueError, KeyError, TypeError):
        return None, None, "admin file unreadable"
    header = {"path": f"audits/mac-posture/{ADMIN_NAME}", "age_days": max(age.days, 0)}
    if age > ADMIN_MAX_AGE:
        return None, header, f"stale ({age.days} days old)"
    return doc, header, ""


def admin_results(doc, reason, home):
    collected = {c.get("id"): c for c in (doc or {}).get("checks", []) if isinstance(c, dict)}
    out = []
    for cid, title, remediation in ADMIN_CHECKS:
        got = collected.get(cid)
        if got is None:
            res = result("needs_admin", reason or "not collected", None)
        else:
            res = result(got.get("status", "error"), got.get("observed", ""), got.get("rc"),
                         got.get("argv"), "", None)
            if "items" in got:
                res["items"] = unique([item(i.get("key"), i.get("detail"), i.get("hash"), home)
                                       for i in got["items"]])
        out.append(finish(cid, title, remediation, res, home))
    return out


def run_checks(ctx: Context):
    out = []
    for cid, title, remediation, check in CHECKS:
        try:
            res = check(ctx)
        except Exception as exc:  # one broken check never stops the audit
            res = result("error", f"check raised {type(exc).__name__}", None)
        out.append(finish(cid, title, remediation, res, ctx.home))
    return out


def build_record(ctx: Context, records_dir: Path) -> dict:
    checks = run_checks(ctx)
    admin, header, reason = read_admin(records_dir, ctx.now)
    checks += admin_results(admin, reason, ctx.home)
    os_value = next((c["observed"] for c in checks if c["id"] == "C23"), "")
    return {"schema": SCHEMA, "run_at": ctx.now.isoformat(timespec="seconds"), "os": os_value,
            "admin_file": header, "reviewed_by": None, "checks": checks}


# --- records -----------------------------------------------------------------

def default_records_dir(script: str) -> Path:
    """overlay/audits/mac-posture beside the installed scripts; refuses a tracked pack copy."""
    base = Path(script).resolve().parents[1]
    if base.parent.name == "packs":
        raise SystemExit("REFUSED: this is the tracked pack copy. Install it into overlay/ "
                         "(see the pack README) or pass --dir.")
    return base / "audits" / "mac-posture"


def write_record(records_dir: Path, record: dict, now: datetime) -> Path:
    records_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(records_dir, 0o700)
    final = records_dir / now.strftime("%Y%m%dT%H%M%SZ.json")
    temp = records_dir / f".tmp-{os.getpid()}"
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(record, fh, indent=1, ensure_ascii=False)
        os.link(temp, final)  # fails if the name exists: records are never overwritten
    finally:
        temp.unlink()
    return final


def list_records(records_dir: Path):
    try:
        return sorted(p for p in records_dir.iterdir() if RECORD_NAME_RE.match(p.name))
    except FileNotFoundError:
        return []


def load_record(path: Path) -> dict:
    doc = json.loads(path.read_text(encoding="utf-8"))
    schema = str(doc.get("schema", ""))
    if schema.split("/")[-1].split(".")[0] != SCHEMA.split("/")[-1] or \
            not schema.startswith("mac_posture/"):
        raise ValueError(f"schema {clean(schema, 40)} is not {SCHEMA}")
    return doc


def last_reviewed(paths):
    for path in reversed(paths):
        try:
            if load_record(path).get("reviewed_by"):
                return path
        except (OSError, ValueError):
            continue
    return None


# --- drift -------------------------------------------------------------------

def by_id(record):
    return {c["id"]: c for c in record.get("checks", [])}


def item_delta(old, new):
    a = {i["key"]: i for i in old.get("items", [])}
    b = {i["key"]: i for i in new.get("items", [])}
    added = [b[k] for k in sorted(set(b) - set(a))]
    removed = [a[k] for k in sorted(set(a) - set(b))]
    changed = [b[k] for k in sorted(set(a) & set(b)) if a[k].get("hash") != b[k].get("hash")]
    return added, removed, changed


def compare(old: dict, new: dict) -> dict:
    a, b = by_id(old), by_id(new)
    out = {"status": [], "observed": [], "inventory": [], "added_checks": sorted(set(b) - set(a)),
           "removed_checks": sorted(set(a) - set(b))}
    for cid in [c for c in b if c in a]:
        was, now = a[cid], b[cid]
        if was.get("status") != now.get("status"):
            out["status"].append((cid, was, now))
        elif cid not in INVENTORY_IDS and was.get("observed") != now.get("observed"):
            out["observed"].append((cid, was, now))
        # an inventory that could not be read on one side is a status change, not a delta
        if cid in INVENTORY_IDS and "items" in was and "items" in now and \
                "needs_admin" not in (was.get("status"), now.get("status")):
            added, removed, changed = item_delta(was, now)
            if added or removed or changed:
                out["inventory"].append((cid, added, removed, changed))
    return out


def title(cid):
    return TITLES.get(cid, "unknown check")


def drift_lines(delta: dict) -> list:
    """Static text at column 0; every record-derived value on a line starting '| '."""
    cid_ok = lambda c: c if c in TITLES else "check"
    lines = []
    if delta["status"]:
        lines.append("Status changed:")
        for cid, was, now in delta["status"]:
            lines.append(f"| {cid_ok(cid)} {title(cid)}: {clean(was.get('status'), 20)} -> "
                         f"{clean(now.get('status'), 20)} ({clean(now.get('observed'))})")
    if delta["observed"]:
        lines.append("Value changed, status same:")
        for cid, was, now in delta["observed"]:
            lines.append(f"| {cid_ok(cid)} {title(cid)}: {clean(was.get('observed'))} -> "
                         f"{clean(now.get('observed'))}")
    if delta["inventory"]:
        lines.append("Inventory changed:")
        for cid, added, removed, changed in delta["inventory"]:
            for word, items in (("added", added), ("removed", removed), ("changed", changed)):
                for it in items:
                    lines.append(f"| {cid_ok(cid)} {word}: {clean(it.get('key'))} "
                                 f"{clean(it.get('detail'))}".rstrip())
    for key, word in (("added_checks", "New checks"), ("removed_checks", "Checks removed")):
        if delta[key]:
            lines.append(f"{word}:")
            lines.append("| " + ", ".join(clean(c, 20) for c in delta[key]))
    return lines or ["No drift."]


def review_due(paths, force=False):
    """(due, reason). Compares the newest record with the last reviewed one."""
    newest = load_record(paths[-1])
    if force:
        return True, "requested with --review"
    reviewed = last_reviewed(paths)
    if reviewed is None:
        return True, "no record has been reviewed yet"
    if reviewed == paths[-1]:
        return False, f"unchanged since {reviewed.name}"
    delta = compare(load_record(reviewed), newest)
    if delta["status"]:
        return True, "status changed since the last reviewed record"
    flagged = [c for c in delta["added_checks"]
               if by_id(newest)[c].get("status") in ("fail", "warn")]
    if flagged:
        return True, "new failing or warning check since the last reviewed record"
    # C15 names the enabled services, so a second one shows up while it stays "warn"
    if any(entry[0] == "C15" for entry in delta["observed"]):
        return True, "sharing services changed since the last reviewed record"
    if any(entry[0] in REVIEW_INVENTORY_IDS for entry in delta["inventory"]):
        return True, "inventory changed since the last reviewed record"
    return False, f"unchanged since {reviewed.name}"


# --- admin collector (runs as root, from collect-admin.sh) -------------------

def _raw(tmp: Path, cid: str):
    try:
        out = (tmp / f"{cid}.out").read_bytes().decode("utf-8", "replace")
        rc = int((tmp / f"{cid}.rc").read_text().strip())
    except (OSError, ValueError):
        return None, ""
    return rc, out


def derive_admin(tmp: Path, arch: str) -> list:
    """A01 and A04 keep derived values only: no volume, user or hardware identifiers."""
    checks = []

    def add(cid, status, observed, rc, argv, items=None):
        entry = {"id": cid, "status": status, "observed": clean(observed), "rc": rc, "argv": argv}
        if items is not None:
            entry["items"] = unique(items)
        checks.append(entry)

    rc, out = _raw(tmp, "A01")
    level = re.search(r"\b(Full|Reduced|Permissive)[ ]+Security\b|Security Mode:\s*"
                      r"(Full|Reduced|Permissive)", out, re.IGNORECASE)
    if arch != "arm64":
        add("A01", "info", "not applicable (not Apple silicon)", rc, ["bputil", "-d"])
    elif level:
        name = (level.group(1) or level.group(2)).capitalize()
        add("A01", "pass" if name == "Full" else "warn", f"{name} Security", rc, ["bputil", "-d"])
    else:
        add("A01", "unreadable", "policy level not recognized", rc, ["bputil", "-d"])

    argv = ["lsof", "-nP", "-iTCP", "-sTCP:LISTEN"]
    rc, out = _raw(tmp, "A02")
    items = parse_listeners(out)
    if rc == 0 or (rc == 1 and not out.strip()):
        add("A02", "info", f"{len(unique(items))} listening sockets", rc, argv, items)
    else:
        add("A02", "unreadable", "lsof failed", rc, argv)

    argv = ["profiles", "show", "-type", "configuration"]
    rc, out = _raw(tmp, "A03")
    items = parse_profiles(out)
    if items or re.search(r"no configuration profiles", out, re.IGNORECASE):
        add("A03", "info", f"{len(unique(items))} system profiles", rc, argv, items)
    else:
        add("A03", "unreadable", "profile list not recognized", rc, argv)

    rc, out = _raw(tmp, "A04")
    if rc == 0:
        count = len([ln for ln in out.splitlines() if "," in ln and UUID_RE.search(ln)])
        add("A04", "info", f"{count} users on the FileVault list (enabled or not; see C04)", rc,
            ["fdesetup", "list"])
    else:
        add("A04", "unreadable", "fdesetup list failed", rc, ["fdesetup", "list"])

    argv = ["cat", "/etc/sudoers", "/etc/sudoers.d/*"]
    rc, out = _raw(tmp, "A05")
    grants = [ln.strip() for ln in out.splitlines()
              if "NOPASSWD" in ln and not ln.lstrip().startswith("#")]
    if rc == 0:
        add("A05", "warn" if grants else "pass", f"{len(grants)} NOPASSWD grants", rc, argv,
            [item(g) for g in grants])
    else:
        add("A05", "unreadable", "sudoers not readable", rc, argv)

    rc, out = _raw(tmp, "A06")
    if rc == 0 and "Records for UID" in out:
        items = parse_btm(out)
        add("A06", "info", f"{len(unique(items))} background items", rc, ["sfltool", "dumpbtm"],
            items)
    else:
        add("A06", "unreadable", "background item dump failed", rc, ["sfltool", "dumpbtm"])
    return checks


def write_admin(dest: Path, doc: dict, uid: int, gid: int) -> None:
    """Write dest/admin.json without following links; the directory is held open throughout."""
    try:
        dirfd = os.open(dest, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError:
        raise SystemExit("REFUSED: records directory is missing or is a symlink; "
                         "run audit-mac.py first.")
    temp = f".admin-{os.getpid()}"
    try:
        info = os.fstat(dirfd)
        if info.st_uid != uid:
            raise SystemExit("REFUSED: records directory is not owned by the invoking user.")
        if info.st_mode & 0o022:
            raise SystemExit("REFUSED: records directory is group- or world-writable.")
        fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600,
                     dir_fd=dirfd)
        try:
            os.fchown(fd, uid, gid)
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(doc, fh, indent=1, ensure_ascii=False)
            os.rename(temp, ADMIN_NAME, src_dir_fd=dirfd, dst_dir_fd=dirfd)
        except BaseException:
            try:
                os.unlink(temp, dir_fd=dirfd)
            except FileNotFoundError:
                pass
            raise
    finally:
        os.close(dirfd)


def admin_main(argv, arch=None) -> int:
    tmp, dest, uid, gid = Path(argv[0]), Path(argv[1]), int(argv[2]), int(argv[3])
    doc = {"schema": ADMIN_SCHEMA,
           "collected_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "checks": derive_admin(tmp, arch or platform.machine())}
    write_admin(dest, doc, uid, gid)
    back = json.loads((dest / ADMIN_NAME).read_text(encoding="utf-8"))
    got = {c["id"]: c["status"] for c in back["checks"]}
    missing = [c[0] for c in ADMIN_CHECKS if not got.get(c[0])]
    if missing:
        print(f"COLLECT FAIL: no status for {', '.join(missing)}", file=sys.stderr)
        return 1
    print("COLLECT OK: " + " ".join(f"{k}={v}" for k, v in sorted(got.items())))
    return 0
