#!/usr/bin/env bash
# new.sh <folder>   puts the Bloodshot workshop into a folder: the sample film, its clock, the sound bench and the checks.
# The folder may already hold plan.md. A folder that already has a film is left alone.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); old=$here/../starter
to=${1:?new.sh <folder>}; mkdir -p "$to"; to=$(cd "$to" && pwd)
[ ! -e "$to/src/film.json" ] || { echo "$to already has a film" >&2; exit 1; }
mkdir -p "$to"/{src,scripts}
cp -r "$here"/{film,fonts,pictures,README.md} "$to/"
cp "$here"/scripts/* "$to/scripts/"
cp -r "$old/audio" "$to/"; cp -r "$old"/src/{film.json,cues,data} "$to/src/"
cp "$old"/scripts/{film.py,cues.py,qa.py,sheet.py,finish.sh,lib.sh,turn.sh,mux.sh,small.sh,patch.sh} "$to/scripts/"
printf 'build/\nout/\naudio/out/\n__pycache__/\n' > "$to/.gitignore"
echo "$to"
