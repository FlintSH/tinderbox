#!/usr/bin/env bash
# Puts a finished mix under a finished picture. The picture is copied bit for bit, so a new mix never costs an encode.
#
#   scripts/mux.sh <picture.mp4> <mix.wav> <out.mp4>
set -euo pipefail
cd "$(dirname "$0")/.."
. scripts/lib.sh
seconds=$(awk -v n="$(frames "$1")" -v r="$(fps)" 'BEGIN{printf "%.6f", n / r}')
ffmpeg -hide_banner -v warning -y -i "$1" -i "$2" -map 0:v:0 -map 1:a:0 -c:v copy -af apad -c:a aac -b:a 320k -ar 48000 \
  -t "$seconds" -video_track_timescale 60000 -movflags +faststart "$3"
