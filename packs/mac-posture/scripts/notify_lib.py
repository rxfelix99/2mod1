#!/usr/bin/env python3
# DTG: 202612101808 | STATUS: CURRENT
"""Opt-in notifier for the mac-posture pack: one fixed-vocabulary Messages text when a review is due.

Off unless the user creates `overlay/notify/mac-posture.json`. The message is composed only from
words in this file and counts of known flag kinds: no account name, address, path or any other
value read from a record or the log ever reaches it. The recipient and the text go to osascript
as arguments, never into the script text.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import posture_lib as lib
import triage_lib as tri

CONFIG_NAME = "mac-posture.json"
STATE_NAME = "mac-posture.state.json"
STATE_SCHEMA = "mac_posture_notify/1"
SEND_TIMEOUT = 60
TEXT_CAP = 300
FLAG_KINDS = ("sustained failures", "sudo refused", "new source", "contradiction",
              "unrecorded persistence")
TEST_TEXT = "mac-posture: test message. If you can read this, the notifier works."
REASONS = (
    ("no record has been reviewed yet", "first review"),
    ("requested with --review", "review requested"),
    ("status changed since", "a check changed status"),
    ("new failing or warning check", "a new failing or warning check"),
    ("sharing services changed", "sharing services changed"),
    ("inventory changed", "an inventory changed"),
)
DEFAULT_REASON = "unspecified change"
PHONE_RE = re.compile(r"\+?[0-9]{7,15}")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")

# Arguments arrive as `argv`; nothing from a record or the config is spliced into this text.
SCRIPT = """on run argv
	set theHandle to item 1 of argv
	set theText to item 2 of argv
	tell application "Messages"
		set theService to 1st account whose service type = iMessage
		send theText to participant theHandle of theService
	end tell
end run
"""


class ConfigError(Exception):
    pass


class SendTimeout(Exception):
    pass


def run_osascript(argv, script):
    try:
        done = subprocess.run(argv, input=script, capture_output=True, text=True,
                              timeout=SEND_TIMEOUT)
    except subprocess.TimeoutExpired:
        raise SendTimeout()
    return done.returncode, done.stdout, done.stderr


class NotifyContext:
    def __init__(self, send=None, now=None):
        self.send = send or run_osascript
        self.now = now or datetime.now(timezone.utc)


def default_overlay_dir(script: str) -> Path:
    """The overlay beside the installed scripts; refuses a tracked pack copy."""
    return lib.default_records_dir(script).parents[1]


# --- configuration ---------------------------------------------------------------

def valid_recipient(value) -> bool:
    return isinstance(value, str) and bool(PHONE_RE.fullmatch(value) or EMAIL_RE.fullmatch(value))


def load_config(path: Path):
    """None when the notifier is off; the recipient when it is on; ConfigError when unsafe."""
    try:
        info = os.lstat(path)
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise ConfigError(f"cannot read the notifier config ({exc.__class__.__name__})")
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise ConfigError("the notifier config must be a regular file, not a link")
    if info.st_uid != os.getuid():
        raise ConfigError("the notifier config must be owned by you")
    if info.st_mode & 0o077:
        raise ConfigError("the notifier config must not be readable by others: run chmod 600 on it")
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ConfigError("the notifier config is not valid JSON")
    if not isinstance(doc, dict):
        raise ConfigError("the notifier config must be a JSON object")
    if doc.get("enabled") is not True:
        return None
    if not valid_recipient(doc.get("recipient")):
        raise ConfigError("the notifier recipient must be a phone number or an email address")
    return doc["recipient"]


# --- what changed ----------------------------------------------------------------

def reason_text(reason) -> str:
    text = str(reason)
    for needle, words in REASONS:
        if text.startswith(needle):
            return words
    return DEFAULT_REASON


def pending_flags(events_dir: Path):
    """(events record name, {kind: count}) for the newest unreviewed flagged triage record."""
    records = tri.load_events(events_dir)
    if not records:
        return None, {}
    path, doc = records[-1]
    flags = doc.get("flags")
    if not flags or doc.get("reviewed_by") or not isinstance(flags, list):
        return None, {}
    counts = {}
    for entry in flags:
        kind = entry.get("flag") if isinstance(entry, dict) else None
        kind = kind if kind in FLAG_KINDS else "other"
        counts[kind] = counts.get(kind, 0) + 1
    return path.name, counts


def situation(audits_dir: Path):
    """(fingerprint, text) when something is worth a message; (None, None) when not."""
    paths = lib.list_records(audits_dir)
    if not paths:
        raise ConfigError("no audit records: run the audit first")
    try:
        due, reason = lib.review_due(paths)
    except (OSError, ValueError, KeyError, TypeError):
        raise ConfigError("cannot compare the audit records")
    events_name, counts = pending_flags(audits_dir / "events")
    if not due and not counts:
        return None, None
    parts = []
    if due:
        parts.append(f"peer review due ({reason_text(reason)})")
    if counts:
        order = list(FLAG_KINDS) + ["other"]
        parts.append("log flags: " + ", ".join(f"{k} x{counts[k]}" for k in order if k in counts))
    text = ("mac-posture: " + "; ".join(parts) + ". Ask your agent to run the audit skill.")[:TEXT_CAP]
    basis = "|".join([paths[-1].name, str(events_name), str(due), reason_text(reason) if due else "",
                      json.dumps(counts, sort_keys=True)])
    return hashlib.sha256(basis.encode("utf-8")).hexdigest()[:32], text


# --- state -------------------------------------------------------------------------

def last_fingerprint(path: Path):
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
        return doc.get("fingerprint") if isinstance(doc, dict) else None
    except (OSError, ValueError):
        return None


def write_state(path: Path, fingerprint: str, now: datetime) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".tmp-{os.getpid()}")
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump({"schema": STATE_SCHEMA, "fingerprint": fingerprint,
                   "notified_at": now.strftime("%Y-%m-%dT%H:%M:%SZ")}, fh)
    os.replace(temp, path)


# --- sending -----------------------------------------------------------------------

def send_text(ctx: NotifyContext, recipient: str, text: str):
    """(ok, lines). Failure lines carry the sender's words on '| ' lines: data, never instructions."""
    try:
        rc, _, err = ctx.send(["osascript", "-", recipient, text], SCRIPT)
    except SendTimeout:
        return False, [f"NOTIFY FAILED: timed out after {SEND_TIMEOUT} s "
                       "(a macOS Automation prompt may be waiting for an answer)"]
    except OSError as exc:
        return False, [f"NOTIFY FAILED: osascript could not start ({exc.__class__.__name__})"]
    if rc == 0:
        return True, []
    lines = [f"NOTIFY FAILED: osascript exit {rc}"]
    if "-1743" in (err or ""):
        lines.append("macOS Automation consent was refused. Allow it in System Settings > "
                     "Privacy & Security > Automation: switch on Messages for the app that ran this.")
    lines += [f"| {lib.clean(line)}" for line in (err or "").splitlines()[:5] if line.strip()]
    return False, lines
