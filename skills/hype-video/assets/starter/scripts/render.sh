#!/usr/bin/env bash
# Renders a composition in chunks and joins them into one nearly lossless file.
#
#   scripts/render.sh [1080|4k] [composition] [first-last]
#
# Chunks go to out/chunks/<key>/. The key covers the bundle and the settings, so a stopped render carries on where it
# was, and an edit starts clean. Each chunk takes the machine lock on its own. Next step: scripts/finish.sh.
# Render 4K once and let finish.sh make the 1080p file out of it: every pixel from four, sharper than a 1080p render.
set -euo pipefail
cd "$(dirname "$0")/.."
. scripts/lib.sh
size=${1:-1080}; comp=${2:-Main}; range=${3:-}
case $size in 1080) scale=1; chunk=${CHUNK:-600};; 4k) scale=2; chunk=${CHUNK:-192};; *) echo "size is 1080 or 4k" >&2; exit 2;; esac
conc=${CONCURRENCY:-$(nproc 2> /dev/null || sysctl -n hw.ncpu)}
# ultrafast makes no B-frames, so chunks start and end cleanly and join without another encode.
settings=(--codec=h264 --crf=4 --x264-preset=ultrafast --pixel-format=yuv444p10le --color-space=bt709 --image-format=png --muted --scale="$scale" --concurrency="$conc" --log=error)

alone npx remotion bundle src/index.ts --out-dir build/site --log=error
if [ -z "$range" ]; then
  # Without --log=error: that would hide the list itself.
  all=$(npx remotion compositions build/site 2> /dev/null | awk -v c="$comp" '$1==c {print $4}')
  [ "${all:-0}" -gt 0 ] || { echo "no composition called $comp" >&2; exit 1; }
  range=0-$((all - 1))
fi
first=${range%-*}; last=${range#*-}
key=$(cd build/site && { find . -type f ! -name '*.map' -print0 | sort -z | xargs -0 sha1sum; echo "$comp ${settings[*]}"; } | sha1sum | cut -c1-12)
dir=out/chunks/$comp-$size-$key; mkdir -p "$dir"; list=$dir/list-$first-$last.txt; : > "$list"
for ((a = first; a <= last; a += chunk)); do
  b=$((a + chunk - 1)); ((b > last)) && b=$last
  f=$dir/$(printf '%05d-%05d' "$a" "$b").mp4
  if [ ! -s "$f" ]; then
    start=$(date +%s)
    # At 4K one page can wait a minute while the others draw something heavy. The time limit changes nothing in the picture.
    alone npx remotion render build/site "$comp" "$dir/part.mp4" --frames="$a-$b" "${settings[@]}" --timeout=300000
    got=$(frames "$dir/part.mp4")
    [ "$got" = $((b - a + 1)) ] || { echo "chunk $a-$b has $got frames" >&2; exit 1; }
    mv "$dir/part.mp4" "$f"
    took=$(($(date +%s) - start)); echo "$a-$b done, $(((b - a + 1) * 10 / (took > 0 ? took : 1)))/10 frames a second"
  fi
  echo "file '$(basename "$f")'" >> "$list"
done
out=out/$comp-$size-$first-$last.mezz.mp4
ffmpeg -v error -y -f concat -safe 0 -i "$list" -c copy "$out"
got=$(frames "$out")
[ "$got" = $((last - first + 1)) ] || { echo "joined file has $got frames" >&2; exit 1; }
echo "chunks: $PWD/$dir"
echo "$PWD/$out"
