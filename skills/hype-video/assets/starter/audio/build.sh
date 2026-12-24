#!/usr/bin/env bash
# build.sh [--final]   lines, score, mix, check: everything about the sound, in about 15 seconds.
# The score is built once. After a change in score.py, desk.py, the takes, a cue, or when a scene moves, it is built again.
set -euo pipefail
cd "$(dirname "$0")"
pick=$(python3 -c 'import json; print(json.load(open("config.json"))["pick"])')
python3 lines.py
stamp=score/stems/$pick.json
if [ ! -f "$stamp" ] || [ -n "$(find score/score.py score/desk.py score/takes ../src/film.json ../src/cues -newer "$stamp" | head -1)" ]; then python3 score/score.py "$pick"; fi
python3 mix.py "$pick"
python3 check.py mix "$@"
