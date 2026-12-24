#!/usr/bin/env bash
# Final H.264 encode and sound for a joined render.
#
#   scripts/finish.sh <in.mezz.mp4> <out.mp4> [mix.wav]
#   HEIGHT=1080 scripts/finish.sh ...     makes the 1080p file out of a 4K render
#
# No grain and no dithering by default. In a near black picture grain turns blotchy or takes four times the data, and
# dithering comes out of the encoder as stripes. Plain rounding keeps flat areas perfectly flat.
# The sound is one file for the whole film and is encoded once, here, so chunk joins can never click.
set -euo pipefail
cd "$(dirname "$0")/.."
. scripts/lib.sh
in=$1; out=$2; audio=${3:-}
grain=${GRAIN:-0}; crf=${CRF:-14}; preset=${PRESET:-slow}; rate=$(fps)
h=$(ffprobe -v error -select_streams v -show_entries stream=height -of csv=p=0 "$in")
size=""
if [ -n "${HEIGHT:-}" ] && [ "$HEIGHT" -lt "$h" ]; then size="scale=-2:$HEIGHT:flags=area+accurate_rnd+full_chroma_int,"; h=$HEIGHT; fi
if [ "$h" -gt 1080 ]; then level=5.2; maxrate=120M; buf=160M; else level=4.2; maxrate=40M; buf=50M; fi
seconds=$(awk -v n="$(frames "$in")" -v r="$rate" 'BEGIN{printf "%.6f", n / r}')
noise=""; [ "$grain" -gt 0 ] && noise=",noise=c0s=$grain:c0f=t+u"
sound=(-an); inputs=(-i "$in")
# The picture sets the length: short sound is padded with silence, long sound is cut.
if [ -n "$audio" ]; then inputs+=(-i "$audio"); sound=(-map 1:a:0 -af apad -c:a aac -b:a 320k -ar 48000); fi
alone ffmpeg -hide_banner -v warning -stats -y "${inputs[@]}" -map 0:v:0 "${sound[@]}" \
  -vf "${size}format=yuv420p10le,scale=sws_dither=none,format=yuv420p$noise" \
  -c:v libx264 -preset "$preset" -crf "$crf" -profile:v high -level "$level" -maxrate "$maxrate" -bufsize "$buf" -g $((rate * 2)) \
  -x264-params "aq-mode=3:deblock=-1,-1" \
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv \
  -t "$seconds" -fps_mode cfr -r "$rate" -video_track_timescale 60000 -movflags +faststart "$out"
