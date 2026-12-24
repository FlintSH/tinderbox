#!/usr/bin/env bash
# draft.sh [first-last]   the whole film at half size with whatever sound there is, to out/draft.mp4. The first thing to look at for pacing.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -n "${IN_TURN:-}" ] || exec scripts/turn.sh "$0" "$@"
range=${1:-}; mkdir -p out
npx remotion bundle src/index.ts --out-dir build/draft --log=error
npx remotion render build/draft Main out/draft-silent.mp4 ${range:+--frames=$range} --scale="${SCALE:-0.5}" --codec=h264 --crf=20 --muted --concurrency="${CONCURRENCY:-6}" --log=error
if [ -f audio/out/mix.wav ] && [ -z "$range" ]; then scripts/mux.sh out/draft-silent.mp4 audio/out/mix.wav out/draft.mp4; else mv out/draft-silent.mp4 out/draft.mp4; fi
echo "$PWD/out/draft.mp4"
