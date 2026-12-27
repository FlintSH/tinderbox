# env.sh: where Bloodshot is and what it needs. Source it from the project folder, in a subshell if other programs follow.
# ~/.config/hype-video/bloodshot.env holds what is special about this machine (library paths, RENDER_LOCK). setup.sh explains it.
_env=${BLOODSHOT_ENV:-$HOME/.config/hype-video/bloodshot.env}
[ ! -f "$_env" ] || . "$_env"
export BLOODSHOT_HOME=${BLOODSHOT_HOME:-$HOME/.local/opt/bloodshot}
[ -x "$BLOODSHOT_HOME/scripts/bloodshot" ] || { echo "no Bloodshot in $BLOODSHOT_HOME: run setup.sh from the skill's assets/bloodshot" >&2; exit 1; }
cores=$(nproc 2> /dev/null || sysctl -n hw.ncpu)
unset _env
