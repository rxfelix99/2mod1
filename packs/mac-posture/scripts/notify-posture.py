#!/usr/bin/env python3
# DTG: 202612101808 | STATUS: CURRENT
"""Send one Messages text when a peer review is due or a log triage flag is unreviewed (opt-in).

Usage:
    python3 overlay/scripts/notify-posture.py [--dry-run] [--test] [--dir PATH]

Off until you create overlay/notify/mac-posture.json (mode 0600) holding
{"enabled": true, "recipient": "<phone number or email of an iMessage account>"}.
The text is fixed wording plus counts of flag kinds; it never carries an account name, address
or path. Each condition is sent once. --dry-run prints the text and sends nothing; --test sends
a fixed test text, which is how to answer macOS's one-time Automation prompt.
Exit codes: 0 sent, off or nothing to report, 2 refused, 3 the send failed.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import posture_lib as lib  # noqa: E402
import notify_lib as nl  # noqa: E402


def refuse(message: str) -> int:
    print(f"REFUSED: {message}", file=sys.stderr)
    return 2


def main(argv=None, ctx=None) -> int:
    parser = argparse.ArgumentParser(description="Opt-in Messages notice for mac-posture.")
    parser.add_argument("--dir", help="Audit records directory (default: overlay/audits/mac-posture).")
    parser.add_argument("--dry-run", action="store_true", help="Print the text; send nothing.")
    parser.add_argument("--test", action="store_true", help="Send a fixed test text.")
    args = parser.parse_args(argv)
    if args.dir:
        audits = Path(args.dir)
        overlay = audits.resolve().parents[1]
    else:
        audits = lib.default_records_dir(__file__)
        overlay = audits.parents[1]
    config = overlay / "notify" / nl.CONFIG_NAME
    state = overlay / "notify" / nl.STATE_NAME
    try:
        recipient = nl.load_config(config)
    except nl.ConfigError as exc:
        return refuse(str(exc))
    if recipient is None:
        print("notifier: off (no enabled overlay/notify/mac-posture.json)")
        return 0
    if args.test:
        fingerprint, text = None, nl.TEST_TEXT
    else:
        try:
            fingerprint, text = nl.situation(audits)
        except nl.ConfigError as exc:
            return refuse(str(exc))
        if text is None:
            print("notifier: on; nothing to report (no review due, no unreviewed flag)")
            return 0
        if nl.last_fingerprint(state) == fingerprint:
            print("notifier: on; already notified for this condition")
            return 0
    if args.dry_run:
        print(f"DRY RUN: would send: {text}")
        return 0
    if ctx is None:
        if sys.platform != "darwin":
            return refuse("the notifier sends through macOS Messages only.")
        ctx = nl.NotifyContext()
    ok, lines = nl.send_text(ctx, recipient, text)
    if not ok:
        print("\n".join(lines))
        return 3
    if fingerprint is not None:
        nl.write_state(state, fingerprint, ctx.now)
    print(f"NOTIFIED: {text}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
