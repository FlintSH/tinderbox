#!/usr/bin/env bash
# Renders the film in chunks and joins them into one nearly lossless file.
#
#   scripts/render.sh [1080|4k] [first-last]
#
# Chunks go to out/chunks/<key>/. The key covers the film and the settings, so a stopped render carries on where it was, and
# an edit starts clean. JOBS chunks (half as many as there are cores) are drawn at a time. Next step: scripts/finish.sh.
# BLUR=auto measures how far things move in each frame and takes 1 to 16 pictures of it. That is most of the time a render
# takes without a graphics card. BLUR=1 is none.
set -euo pipefail
cd "$(dirname "$0")/.."
. scripts/lib.sh
if [ "${1:-}" = --chunk ]; then # one chunk, called by the loop below: --chunk <file> <first> <last>
  f=$2; a=$3; b=$4; start=$(date +%s); tmp=${f%.mp4}.part
  # shellcheck disable=SC2086
  (. scripts/env.sh; LP_NUM_THREADS=$THREADS build/film --render "$tmp.rgb.mov" --backend ffmpeg --no-audio --no-verify --shutter-samples "$BLUR" --from "f$a" --to "f$((b + 1))" $SIZE > "$tmp.log" 2>&1) ||
    { tail -5 "$tmp.log" >&2; exit 1; }
  # No B-frames, so chunks start and end cleanly and join without another encode.
  ffmpeg -nostdin -hide_banner -v error -y -i "$tmp.rgb.mov" -vf "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=$PIX" \
    -c:v libx264 -preset ultrafast -crf "$QUALITY" -color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv -video_track_timescale 60000 "$tmp.mp4"
  got=$(frames "$tmp.mp4"); rm "$tmp.rgb.mov" "$tmp.log"
  [ "$got" = $((b - a + 1)) ] || { echo "chunk $a-$b has $got frames" >&2; exit 1; }
  mv "$tmp.mp4" "$f"
  took=$(($(date +%s) - start)); echo "$a-$b done in $took s"
  exit
fi
size=${1:-1080}; range=${2:-}
export BLUR=${BLUR:-auto} SIZE= PIX=yuv444p10le QUALITY=4
case $size in 1080) chunk=${CHUNK:-48};; draft) chunk=${CHUNK:-96} PIX=yuv420p QUALITY=16;; 4k) chunk=${CHUNK:-48} SIZE="--size 3840x2160 --scale 2";; *) echo "size is 1080 or 4k" >&2; exit 2;; esac
scripts/film.sh
(. scripts/env.sh; echo "$cores") > build/cores; cores=$(cat build/cores)
jobs=${JOBS:-$((cores / 2 > 0 ? cores / 2 : 1))}; export THREADS=${THREADS:-4}
total=$(python3 -c 'import sys; sys.path.insert(0, "scripts"); import film; print(film.DURATION)')
[ -n "$range" ] || range=0-$((total - 1))
first=${range%-*}; last=${range#*-}
key=$( (cat build/film.key; echo "$SIZE $BLUR $PIX $QUALITY") | { sha1sum 2> /dev/null || shasum; } | cut -c1-12)
dir=out/chunks/film-$size-$key; mkdir -p "$dir"; list=$dir/list-$first-$last.txt; : > "$list"; todo=()
for ((a = first; a <= last; a += chunk)); do
  b=$((a + chunk - 1)); ((b > last)) && b=$last
  f=$dir/$(printf '%05d-%05d' "$a" "$b").mp4
  [ -s "$f" ] || todo+=("$f" "$a" "$b")
  echo "file '$(basename "$f")'" >> "$list"
done
run=(xargs -n 3 -P "$jobs" scripts/render.sh --chunk)
start=$(date +%s)
# A draft already has its turn. A real render has the machine for itself.
if [ ${#todo[@]} -gt 0 ]; then if [ -n "${IN_TURN:-}" ]; then printf '%s\n' "${todo[@]}" | "${run[@]}"; else printf '%s\n' "${todo[@]}" | alone "${run[@]}"; fi; fi
out=out/film-$size-$first-$last.mezz.mp4
ffmpeg -v error -y -f concat -safe 0 -i "$list" -c copy "$out"
got=$(frames "$out")
[ "$got" = $((last - first + 1)) ] || { echo "joined file has $got frames" >&2; exit 1; }
echo "$got frames in $(($(date +%s) - start)) s. Chunks: $PWD/$dir"
echo "$PWD/$out"
