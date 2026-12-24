#!/usr/bin/env bash
# small.sh <in.mezz.mp4> <mix.wav> <out.mp4> [MB]   a 1080p copy under a size limit (10 MB unless said otherwise), in two passes.
#
# GitHub, chats and forums play a video in place only up to a limit. Flat graphics take it well: 58 seconds in 9.5 MB looked the same as
# the 23 MB file. Compare anyway, the worst frames are listed at the end. Under about 700 kbps go down to HEIGHT=720 instead.
set -euo pipefail
cd "$(dirname "$0")/.."
. scripts/lib.sh
in=$1; audio=$2; out=$3; mb=${4:-10}; h=${HEIGHT:-1080}; rate=$(fps); voice=${AUDIO_KBPS:-160}
seconds=$(awk -v n="$(frames "$in")" -v r="$rate" 'BEGIN{printf "%.6f", n / r}')
# 5 percent stay free: the encoder misses its target by a little, and the container takes some.
kbps=$(awk -v m="$mb" -v s="$seconds" -v a="$voice" 'BEGIN{printf "%d", m * 1000000 * 8 * 0.95 / s / 1000 - a}')
[ "$kbps" -ge 700 ] || echo "only $kbps kbps for the picture: try HEIGHT=720" >&2
tmp=$(mktemp -d "$(dirname "$out")/small.XXXX"); trap 'rm -rf "$tmp"' EXIT
picture=(-map 0:v:0 -an -vf "scale=-2:$h:flags=area+accurate_rnd+full_chroma_int,format=yuv420p10le,scale=sws_dither=none,format=yuv420p"
  -c:v libx264 -preset slower -b:v "${kbps}k" -maxrate "$((kbps * 5))k" -bufsize "$((kbps * 10))k" -profile:v high -g $((rate * 4)) -x264-params "aq-mode=3:deblock=-1,-1"
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv -t "$seconds" -fps_mode cfr -r "$rate" -video_track_timescale 60000)
# The sound goes in afterwards: with it in the same command the second pass fails on its log file.
alone ffmpeg -hide_banner -v error -y -i "$in" "${picture[@]}" -pass 1 -passlogfile "$tmp/two" -f null /dev/null
alone ffmpeg -hide_banner -v error -y -i "$in" "${picture[@]}" -pass 2 -passlogfile "$tmp/two" "$tmp/picture.mp4"
ffmpeg -hide_banner -v error -y -i "$tmp/picture.mp4" -i "$audio" -map 0:v:0 -map 1:a:0 -c:v copy -af apad -c:a aac -b:a "${voice}k" -ar 48000 -t "$seconds" -video_track_timescale 60000 -movflags +faststart "$out"
size=$(wc -c < "$out"); awk -v s="$size" -v m="$mb" 'BEGIN{if (s > m * 1000000) {print "too big: " s; exit 1}}'
echo "$out: $size bytes, $kbps kbps picture"
# Where it is furthest from the original
ffmpeg -v error -i "$out" -i "$in" -lavfi "[1:v]scale=-2:$h:flags=area,format=yuv420p[a];[0:v][a]ssim=stats_file=-" -f null - |
  awk '{split($1, n, ":"); split($(NF - 1), a, ":"); print a[2], n[2] - 1}' | sort -n | awk '{v[NR] = $1; f[NR] = $2} END{printf "SSIM median %.4f, lowest %.4f at frames", v[int(NR / 2) + 1], v[1]; for (i = 1; i <= 5 && i <= NR; i++) printf " %d", f[i]; print ""}'
