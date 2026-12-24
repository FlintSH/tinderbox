#!/usr/bin/env bash
# motion.sh <scene> [first-last]   renders one scene at half size to out/motion/<scene>.mp4, to see how it moves.
# Bundles only that scene. Waits for its turn on the machine by itself. No sound: with sound use scripts/draft.sh.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -n "${IN_TURN:-}" ] || exec scripts/turn.sh "$0" "$@"
id=$1; range=${2:-}
mkdir -p out/motion
npx remotion bundle "$(node scripts/entry.mjs "$id")" --out-dir "build/motion-$id" --log=error
npx remotion render "build/motion-$id" "scene-$id" "out/motion/$id.mp4" ${range:+--frames=$range} --scale="${SCALE:-0.5}" --codec=h264 --crf=16 --muted --concurrency="${CONCURRENCY:-4}" --log=error
echo "$PWD/out/motion/$id.mp4"
