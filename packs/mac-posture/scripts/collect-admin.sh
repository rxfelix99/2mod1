#!/bin/bash
# DTG: 202612081703 | STATUS: CURRENT
# Optional admin-only checks (A01-A06). Read-only. You run it, never an agent, and only
# from its root-owned install folder (see the pack README, "Admin-only checks"):
#     sudo /bin/bash "/Library/Application Support/mac-posture/collect-admin.sh" \
#         "$PWD/overlay/audits/mac-posture"
# Read the installed collect-admin.sh and posture_lib.py before you run it: root executes both.
# Writes one file, admin.json, owned by you, into the records folder you name.
set -u
PATH=/usr/bin:/bin:/usr/sbin:/sbin
umask 077

refuse() { echo "REFUSED: $*" >&2; exit 2; }

# require_trusted UID PATH...: each path exists, is no symlink, is owned by UID (the
# collector passes 0, root) and is not group- or world-writable.
require_trusted() {
  local owner=$1 path info
  shift
  for path in "$@"; do
    [ -L "$path" ] && refuse "a symlink: $path"
    [ -e "$path" ] || refuse "missing: $path"
    info=$(/usr/bin/stat -f '%u %Lp' "$path") || refuse "cannot inspect: $path"
    [ "${info%% *}" = "$owner" ] || refuse "not owned by root: $path"
    (( 8#${info##* } & 8#022 )) && refuse "group- or world-writable: $path"
  done
  return 0
}

require_records_arg() {
  [ $# -eq 1 ] && [ "${1#/}" != "$1" ] || refuse "give the records folder as one absolute path."
}

collect() {
  id=$1
  shift
  "$@" >"$raw/$id.out" 2>&1 </dev/null
  echo $? >"$raw/$id.rc"
}

main() {
  [ "$(/usr/bin/uname -s)" = "Darwin" ] || refuse "macOS only."
  [ "$(/usr/bin/id -u)" -eq 0 ] || refuse "run with sudo."
  [ -n "${SUDO_UID:-}" ] && [ -n "${SUDO_GID:-}" ] || refuse "SUDO_UID is not set."
  require_records_arg "$@"

  here=$(cd "$(/usr/bin/dirname "$0")" && pwd -P) || exit 2
  require_trusted 0 "$here" "$here/collect-admin.sh" "$here/posture_lib.py"
  dest=$1
  raw=$(/usr/bin/mktemp -d /private/tmp/mac-posture.XXXXXX) || exit 2
  trap '/bin/rm -rf "$raw"' EXIT
  trap 'exit 130' INT TERM

  [ "$(/usr/bin/uname -m)" = "arm64" ] && collect A01 /usr/bin/bputil -d
  collect A02 /usr/sbin/lsof -nP -iTCP -sTCP:LISTEN
  collect A03 /usr/bin/profiles show -type configuration
  collect A04 /usr/bin/fdesetup list
  shopt -s nullglob
  collect A05 /bin/cat /etc/sudoers /etc/sudoers.d/*
  collect A06 /usr/bin/sfltool dumpbtm

  # Python parses the raw text and builds the JSON; no JSON is built in shell.
  /usr/bin/python3 -I -B - "$here" "$raw" "$dest" "$SUDO_UID" "$SUDO_GID" <<'PY2'
import sys
sys.path.insert(0, sys.argv[1])
import posture_lib
sys.exit(posture_lib.admin_main(sys.argv[2:]))
PY2
}

# Run only when executed; sourcing (the tests) defines the guards and runs nothing.
if [ "${BASH_SOURCE[0]}" = "$0" ]; then
  main "$@"
fi
