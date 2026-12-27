#!/usr/bin/env bash
# draft.sh [first-last | scene]   the film without motion blur, with whatever sound there is, to out/draft.mp4. The first thing to look at for pacing.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -n "${IN_TURN:-}" ] || { . scripts/env.sh; exec scripts/turn.sh "$0" "$@"; }
scripts/film.sh
range=${1:-}; out=out/draft.mp4
if [ -n "$range" ] && [[ ! $range =~ ^[0-9]+-[0-9]+$ ]]; then out=out/$range.mp4; range=$(python3 -c 'import sys; sys.path.insert(0, "scripts"); import film; print(next((f"{a}-{b - 1}" for i, a, b in film.SCENES if i == sys.argv[1]), ""))' "$range"); [ -n "$range" ] || { echo "no such scene" >&2; exit 1; }; fi
[ -n "$range" ] || range=0-$(python3 -c 'import sys; sys.path.insert(0, "scripts"); import film; print(film.DURATION - 1)')
mkdir -p out
BLUR=1 JOBS=${JOBS:-4} scripts/render.sh draft "$range"
silent=out/film-draft-$range.mezz.mp4
if [ -f audio/out/mix.wav ] && [[ $range == 0-* ]]; then scripts/mux.sh "$silent" audio/out/mix.wav "$out"; else ffmpeg -v error -y -i "$silent" -c copy -movflags +faststart "$out"; fi
echo "$PWD/$out"
