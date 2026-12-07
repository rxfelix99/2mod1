#!/bin/bash
# DTG: 202612070137 | STATUS: CURRENT
# Optional admin-only checks (A01-A06). Read-only. You run it, never an agent:
#     sudo /bin/bash overlay/scripts/collect-admin.sh
# Read this file and posture_lib.py before you run it: root executes both.
# Writes one file, overlay/audits/mac-posture/admin.json, owned by you.
set -u
PATH=/usr/bin:/bin:/usr/sbin:/sbin
umask 077

[ "$(/usr/bin/uname -s)" = "Darwin" ] || { echo "REFUSED: macOS only." >&2; exit 2; }
[ "$(/usr/bin/id -u)" -eq 0 ] || { echo "REFUSED: run with sudo." >&2; exit 2; }
[ -n "${SUDO_UID:-}" ] && [ -n "${SUDO_GID:-}" ] || { echo "REFUSED: SUDO_UID is not set." >&2; exit 2; }

here=$(cd "$(/usr/bin/dirname "$0")" && pwd -P) || exit 2
dest="$(/usr/bin/dirname "$here")/audits/mac-posture"
raw=$(/usr/bin/mktemp -d /private/tmp/mac-posture.XXXXXX) || exit 2
trap '/bin/rm -rf "$raw"' EXIT
trap 'exit 130' INT TERM

collect() {
  id=$1
  shift
  "$@" >"$raw/$id.out" 2>&1 </dev/null
  echo $? >"$raw/$id.rc"
}

[ "$(/usr/bin/uname -m)" = "arm64" ] && collect A01 /usr/bin/bputil -d
collect A02 /usr/sbin/lsof -nP -iTCP -sTCP:LISTEN
collect A03 /usr/bin/profiles show -type configuration
collect A04 /usr/bin/fdesetup list
shopt -s nullglob
collect A05 /bin/cat /etc/sudoers /etc/sudoers.d/*
collect A06 /usr/bin/sfltool dumpbtm

# Python parses the raw text and builds the JSON; no JSON is built in shell.
/usr/bin/python3 -I -B - "$here" "$raw" "$dest" "$SUDO_UID" "$SUDO_GID" <<'PY'
import sys
sys.path.insert(0, sys.argv[1])
import posture_lib
sys.exit(posture_lib.admin_main(sys.argv[2:]))
PY
