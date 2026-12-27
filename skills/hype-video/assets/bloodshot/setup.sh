#!/usr/bin/env bash
# setup.sh   once per machine: gets Bloodshot at the version this kit was written for and says what is missing.
# Again after that it only checks. BLOODSHOT_HOME says where (~/.local/opt/bloodshot).
#
# Linux wants FFmpeg 8 with headers, wgpu-native 29 with WGPU_HOME, clang, and the headers listed in docs/setup.md
# ("Linux (headless)"). Put paths that only this machine needs into ~/.config/hype-video/bloodshot.env, as exports.
# Without root, unpack the packages into a folder and name it there in CPATH, LIBRARY_PATH and LD_LIBRARY_PATH.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
version=fa47898dacede5d18572f975c8987950b59cb4ac
[ ! -f "$HOME/.config/hype-video/bloodshot.env" ] || . "$HOME/.config/hype-video/bloodshot.env"
home=${BLOODSHOT_HOME:-$HOME/.local/opt/bloodshot}
if [ ! -d "$home/.git" ]; then git clone --quiet https://github.com/anomalyco/bloodshot "$home"; git -C "$home" checkout --quiet "$version"; fi
at=$(git -C "$home" rev-parse HEAD)
[ "$at" = "$version" ] || echo "Bloodshot is at ${at:0:9}, the kit was written for ${version:0:9}. There is no compatibility before 1.0, so go back to that one if the sample doesn't build."
# Adaptive motion blur stops on a frame with more than 64 triangles. The patch makes its buffers larger, nothing else.
if git -C "$home" apply --check "$here/engine.patch" 2> /dev/null; then git -C "$home" apply "$here/engine.patch"; echo "patched"
elif ! git -C "$home" apply --reverse --check "$here/engine.patch" 2> /dev/null; then echo "engine.patch does not fit this version. Look whether it is still needed." >&2; fi
cd "$home"
./scripts/bloodshot setup
try=$(mktemp -d); trap 'rm -rf "$try"' EXIT
"$here/new.sh" "$try/film" > /dev/null
cd "$try/film"
scripts/check.sh && IN_TURN=1 SINGLE=1 scripts/look.sh 40 > /dev/null && echo "Bloodshot builds, checks and draws here."
