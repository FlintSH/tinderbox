#!/usr/bin/env bash
# film.sh   builds film/*.blood into the program build/film. Two seconds, and nothing at all if nothing changed.
# look.sh, draft.sh and render.sh run it by themselves. Compiler errors name the file with its line.
#
# Bloodshot only builds films inside its own checkout, and there one broken film stops every other one from building. So
# the sources are in there only while the compiler runs, under a lock, and builds of several projects take turns.
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
. scripts/env.sh
mkdir -p build
name=hype_$(printf %s "$root" | { sha1sum 2> /dev/null || shasum; } | cut -c1-10)
exec 7> "$BLOODSHOT_HOME/.hype-build.lock"
! command -v flock > /dev/null || flock 7
python3 scripts/clock.py build/clock.blood "bloodshot.$name" "$root/fonts"
key=$(cat film/*.blood build/clock.blood "$BLOODSHOT_HOME/.git/HEAD" | { sha1sum 2> /dev/null || shasum; } | cut -c1-40)
if [ -x build/film ] && [ "$(cat build/film.key 2> /dev/null)" = "$key" ]; then exit 0; fi
src=$BLOODSHOT_HOME/src/examples/hype/$name
trap 'rm -rf "$src" "$BLOODSHOT_HOME/target/$name"; rmdir "$BLOODSHOT_HOME/src/examples/hype" 2> /dev/null || true' EXIT
rm -rf "$src"; mkdir -p "$src"
for f in film/*.blood; do sed "s/bloodshot\.FILM/bloodshot.$name/" "$f" > "$src/$(basename "$f")"; done
cp build/clock.blood "$src/"
if ! (cd "$BLOODSHOT_HOME" && ./scripts/bloodshot build "$name" 7>&-) > build/film.log 2>&1; then
  sed "s#[^ ]*src/examples/hype/$name/#film/#g; s/$name/FILM/g" build/film.log | head -c 6000 >&2
  exit 1
fi
cp "$BLOODSHOT_HOME/target/$name" build/film.new && mv build/film.new build/film
echo "$key" > build/film.key
