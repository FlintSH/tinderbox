#!/usr/bin/env bash
# Puts newly rendered ranges into an older render, so a small change to a finished film never costs a whole render.
#
#   scripts/patch.sh <old chunks dir> <new chunks dir> <out.mezz.mp4> <first-last>...
#
# After an edit, render only the chunks it touches with the same CHUNK size (render.sh prints the folders):
#   CHUNK=192 scripts/render.sh 4k Main 384-575
# A range has to be complete in the new folder and to begin and end on chunk borders of the old one (or the film's end).
# The chunks have no B-frames, so they can be cut and joined there without touching a pixel. Compare a frame outside the
# change afterwards: it has to be the same picture as before.
set -euo pipefail
cd "$(dirname "$0")/.."
. scripts/lib.sh
old=$1; new=$2; out=$3; shift 3
rate=$(fps); total=$(python3 -c 'import sys; sys.path.insert(0, "scripts"); import film; print(film.DURATION)')
tmp=$(mktemp -d "$(dirname "$out")/patch.XXXX"); trap 'rm -rf "$tmp"' EXIT
list=$tmp/list.txt; : > "$list"; pos=0; n=0
keep() { # keep <from> <to>: frames of the old render, cut at chunk borders
  local a=$1 b=$2 f s e x y p
  for f in "$old"/[0-9]*-[0-9]*.mp4; do
    s=$(basename "$f" .mp4); e=$((10#${s#*-})); s=$((10#${s%-*}))
    x=$((a > s ? a : s)); y=$((b < e ? b : e)); ((x > y)) && continue
    n=$((n + 1)); p=$tmp/$(printf '%03d' $n).mp4
    if ((x == s && y == e)); then ln -s "$(realpath "$f")" "$p"
    else ffmpeg -v error -y $( ((x > s)) && awk -v q=$((x - s)) -v r="$rate" 'BEGIN{printf "-ss %.6f", q / r}') -i "$f" -frames:v $((y - x + 1)) -c copy "$p"; fi
    [ "$(frames "$p")" = $((y - x + 1)) ] || { echo "part $x-$y has $(frames "$p") frames: not a key frame of the old render" >&2; exit 1; }
    echo "file '$(basename "$p")'" >> "$list"; echo "old $x-$y"
  done
}
for r in "$@"; do
  a=${r%-*}; b=${r#*-}; ((a > pos)) && keep $pos $((a - 1))
  while read -r _ f; do
    f=${f//\'/}; n=$((n + 1)); p=$tmp/$(printf '%03d' $n).mp4
    ln -s "$(realpath "$new/$f")" "$p"; echo "file '$(basename "$p")'" >> "$list"; echo "new ${f%.mp4}"
  done < "$new/list-$r.txt"
  pos=$((b + 1))
done
((pos < total)) && keep $pos $((total - 1))
ffmpeg -v error -y -f concat -safe 0 -i "$list" -c copy "$out"
[ "$(frames "$out")" = "$total" ] || { echo "$out has $(frames "$out") frames, the film has $total" >&2; exit 1; }
echo "$out has $total frames"
