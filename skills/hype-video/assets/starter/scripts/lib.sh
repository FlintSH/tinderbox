# lib.sh: shared by the render scripts. Source it.
lock=${RENDER_LOCK:-${XDG_STATE_HOME:-$HOME/.local/state}/render.lock}
mkdir -p "$(dirname "$lock")"; [ -e "$lock" ] || : > "$lock"
# alone <command...>: holds the machine lock alone while it runs. Previews wait for it. Without flock (macOS) it just runs.
alone() { if command -v flock > /dev/null; then flock -o "$lock" "$@"; else "$@"; fi; }
# frames <file>: how many pictures are really in it
frames() { ffprobe -v error -select_streams v -count_packets -show_entries stream=nb_read_packets -of csv=p=0 "$1"; }
fps() { node -p 'JSON.parse(require("fs").readFileSync("src/film.json")).fps'; }
