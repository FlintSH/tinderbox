#!/usr/bin/env bash
# look.sh <frames> [out.png]   draws frames as they will be in the film and puts them on contact sheets in out/look/
#   frames: "0,40,80", "0-240/20", or counted from a scene: "race+12", "race+0-90/10". Comma separated, all of them mix.
#   COLS=3 frames in a row. COLS=1 is for type and edges. SIZE=4k draws the 4K file, each frame for itself.
#   BLUR=1 leaves the motion blur out. SINGLE=1 keeps every frame.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -n "${IN_TURN:-}" ] || { . scripts/env.sh; exec scripts/turn.sh "$0" "$@"; }
scripts/film.sh
spec=${1:?which frames? see the top of look.sh}; out=${2:-out/look/sheet.png}
picks=$(python3 - "$spec" <<'P'
import re, sys
sys.path.insert(0, "scripts")
import film
starts = {s: a for s, a, _ in film.SCENES}
seen = {}
for part in sys.argv[1].split(","):
    m = re.fullmatch(r"(?:(.+)\+)?(\d+)(?:-(\d+)(?:/(\d+))?)?", part.strip())
    if not m and part.strip() in starts: m = re.fullmatch(r"(?:(.+)\+)?(\d+)(?:-(\d+)(?:/(\d+))?)?", part.strip() + "+0")
    if not m or (m[1] and m[1] not in starts): sys.exit(f"{part!r}: neither a frame nor one of the scenes {', '.join(starts)}")
    a, b = int(m[2]), int(m[3] or m[2])
    for f in range(a, b + 1, int(m[4] or 1)):
        f += starts.get(m[1], 0)
        if 0 <= f < film.DURATION: seen[f] = 1
print(",".join(f"f{f}" for f in sorted(seen)))
P
)
[ -n "$picks" ] || { echo "no such frames" >&2; exit 1; }
dir=$(mktemp -d "${TMPDIR:-/tmp}/look.XXXX"); trap 'rm -rf "$dir"' EXIT
size=(); [ "${SIZE:-}" != 4k ] || size=(--size 3840x2160 --scale 2)
# Four at a time, each with every fourth frame: neighbours cost about the same.
pids=(); IFS=, read -ra all <<< "$picks"
for ((k = 0; k < 4 && k < ${#all[@]}; k++)); do
  part=; for ((i = k; i < ${#all[@]}; i += 4)); do part+=${part:+,}${all[i]}; done
  (. scripts/env.sh; LP_NUM_THREADS=4 exec build/film --stills "$dir" --at "$part" --shutter-samples "${BLUR:-auto}" ${size[@]+"${size[@]}"} > "build/look$k.log" 2>&1) & pids+=($!)
done
for k in "${!pids[@]}"; do wait "${pids[k]}" || { tail -5 "build/look$k.log" >&2; exit 1; }; done
mkdir -p "$(dirname "$out")"
if [ -n "${SINGLE:-}" ] || [ "${SIZE:-}" = 4k ]; then mkdir -p out/look; for f in "$dir"/*.png; do mv "$f" out/look/; echo "$PWD/out/look/$(basename "$f")"; done; exit; fi
labels=(); while read -r f; do labels+=("$(python3 -c 'import sys; sys.path.insert(0, "scripts"); import film; f = int(sys.argv[1]); s = film.scene_of(f); print(f"{f}  {s}+{f - dict((i, a) for i, a, _ in film.SCENES)[s]}")' "$f")=$dir/f$f.png"); done < <(tr -d f <<< "$picks" | tr , '\n')
python3 scripts/sheet.py "$out" "${COLS:-3}" "${labels[@]}"
