#!/usr/bin/env bash
# turn.sh <command...>   runs a short preview job without disturbing anyone else on the machine.
# Up to SLOTS (2) previews run at once, at low priority. They share the machine lock with each other, wait for whoever
# holds it alone (a benchmark, a final render), and stand back as soon as someone like that is waiting.
# RENDER_LOCK names the lock file. Give every project on the machine the same one. Without flock (macOS) it just runs.
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
[ -n "${IN_TURN:-}" ] && exec "$@"
export IN_TURN=1
command -v flock > /dev/null || exec nice -n 10 "$@"
lock=${RENDER_LOCK:-${XDG_STATE_HOME:-$HOME/.local/state}/render.lock}
mkdir -p "$here/build/slots" "$(dirname "$lock")"
[ -e "$lock" ] || : > "$lock"
inode=$(stat -c %i "$lock")
waiting() { [ -r /proc/locks ] && grep -qE "^[0-9]+: +-> FLOCK +ADVISORY +WRITE .*:$inode " /proc/locks; }
while :; do
  for ((i = 1; i <= ${SLOTS:-2}; i++)); do
    exec 8> "$here/build/slots/$i"
    if flock -n 8; then
      while waiting; do sleep 1; done
      exec 9< "$lock"
      flock -s 9
      code=0
      nice -n 10 "$@" 8>&- 9>&- || code=$?
      exit "$code"
    fi
    exec 8>&-
  done
  sleep 1
done
