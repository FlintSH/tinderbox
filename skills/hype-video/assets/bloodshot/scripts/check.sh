#!/usr/bin/env bash
# check.sh   builds the film, checks the cues and lets the verifier look at every frame. Seconds, so run it after every edit.
set -euo pipefail
cd "$(dirname "$0")/.."
scripts/film.sh
. scripts/env.sh
code=0
python3 scripts/cues.py || code=1
python3 scripts/check.py || code=1
exit $code
