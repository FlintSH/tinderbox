#!/bin/sh
# tinderbox installer for linux and macos
# usage:
#   curl -fsSL https://raw.githubusercontent.com/FlintSH/tinderbox/main/install.sh | sh
#   sh install.sh [--no-setup] [--defaults] [--no-modify-path] [--dir PATH] [--bin-dir PATH]
set -eu

REPO="${TINDERBOX_REPO:-https://github.com/FlintSH/tinderbox.git}"
REF="${TINDERBOX_REF:-main}"
INSTALL_DIR="${TINDERBOX_INSTALL_DIR:-$HOME/.local/share/tinderbox/repo}"
BIN_DIR="${TINDERBOX_BIN_DIR:-$HOME/.local/bin}"
NO_SETUP="${TINDERBOX_NO_SETUP:-0}"
MODIFY_PATH=1
case "${TINDERBOX_NO_MODIFY_PATH:-}" in
  ""|0) ;;
  *) MODIFY_PATH=0 ;;
esac
DEFAULTS=0

usage() {
  cat <<'EOF'
usage: install.sh [options]

installs tinderbox and links the tb command.

options:
  --no-setup       install without launching tb setup
  --defaults       run tb setup --defaults non-interactively
  --no-modify-path leave shell config files alone
  --dir PATH       clone directory (default: ~/.local/share/tinderbox/repo)
  --bin-dir PATH   symlink directory for tb (default: ~/.local/bin)
  -h, --help       show this help

environment overrides:
  TINDERBOX_REPO          git repo url
  TINDERBOX_REF           branch, tag, or commit (default: main)
  TINDERBOX_INSTALL_DIR   clone directory
  TINDERBOX_BIN_DIR       bin directory
  TINDERBOX_NO_SETUP      set to 1 to skip tb setup
  TINDERBOX_NO_MODIFY_PATH  set to 1 to leave shell config files alone
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    --no-setup)
      NO_SETUP=1
      ;;
    --defaults)
      DEFAULTS=1
      ;;
    --no-modify-path)
      MODIFY_PATH=0
      ;;
    --dir)
      shift
      if [ $# -eq 0 ] || [ -z "$1" ]; then
        printf '[err] --dir requires a path\n' >&2
        exit 2
      fi
      INSTALL_DIR="$1"
      ;;
    --dir=*)
      INSTALL_DIR="${1#--dir=}"
      if [ -z "$INSTALL_DIR" ]; then
        printf '[err] --dir requires a path\n' >&2
        exit 2
      fi
      ;;
    --bin-dir)
      shift
      if [ $# -eq 0 ] || [ -z "$1" ]; then
        printf '[err] --bin-dir requires a path\n' >&2
        exit 2
      fi
      BIN_DIR="$1"
      ;;
    --bin-dir=*)
      BIN_DIR="${1#--bin-dir=}"
      if [ -z "$BIN_DIR" ]; then
        printf '[err] --bin-dir requires a path\n' >&2
        exit 2
      fi
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      printf '[err] unknown option: %s\n' "$1" >&2
      printf 'run install.sh --help for options.\n' >&2
      exit 2
      ;;
  esac
  shift
done

# palette (terminal colors when stdout is a tty and NO_COLOR is unset)
C_PRIMARY=""
C_DIM=""
C_BRIGHT=""
C_CYAN=""
C_GREEN=""
C_AMBER=""
C_RED=""
C_MUTED=""
C_BOLD=""
C_RESET=""

if [ -t 1 ] && [ -z "${NO_COLOR:-}" ] && [ "${TERM:-}" != "dumb" ]; then
  ESC="$(printf '\033')"
  TRUECOLOR=0
  case "${COLORTERM:-}" in
    *truecolor*|*24bit*) TRUECOLOR=1 ;;
  esac
  if [ -n "${WT_SESSION:-}" ]; then
    TRUECOLOR=1
  fi
  case "${TERM_PROGRAM:-}" in
    iTerm.app|WezTerm|ghostty|vscode|Hyper) TRUECOLOR=1 ;;
  esac
  if [ "$TRUECOLOR" = 1 ]; then
    C_PRIMARY="${ESC}[38;2;134;124;255m"
    C_DIM="${ESC}[38;2;107;99;204m"
    C_BRIGHT="${ESC}[38;2;164;153;255m"
    C_CYAN="${ESC}[38;2;0;255;255m"
    C_GREEN="${ESC}[38;2;0;255;65m"
    C_AMBER="${ESC}[38;2;255;170;0m"
    C_RED="${ESC}[38;2;255;68;68m"
    C_MUTED="${ESC}[38;2;153;153;153m"
  else
    C_PRIMARY="${ESC}[35m"
    C_DIM="${ESC}[2;35m"
    C_BRIGHT="${ESC}[1;35m"
    C_CYAN="${ESC}[36m"
    C_GREEN="${ESC}[32m"
    C_AMBER="${ESC}[33m"
    C_RED="${ESC}[31m"
    C_MUTED="${ESC}[90m"
  fi
  C_BOLD="${ESC}[1m"
  C_RESET="${ESC}[0m"
fi

say_section() {
  printf '\n%s//%s %s%s%s\n' "$C_DIM" "$C_RESET" "${C_BOLD}${C_PRIMARY}" "$1" "$C_RESET"
}

say_ok() {
  printf '  %s[ok]%s   %s\n' "$C_GREEN" "$C_RESET" "$1"
}

say_info() {
  printf '  %s[info]%s %s\n' "$C_CYAN" "$C_RESET" "$1"
}

say_warn() {
  printf '  %s[warn]%s %s\n' "$C_AMBER" "$C_RESET" "$1"
}

say_err() {
  printf '  %s[err]%s  %s\n' "$C_RED" "$C_RESET" "$1" >&2
}

say_hint() {
  printf '  %s[hint]%s %s\n' "$C_MUTED" "$C_RESET" "$1"
}

say_next() {
  printf '  %s[next]%s %s\n' "$C_BRIGHT" "$C_RESET" "$1"
}

normalize_repo() {
  u="$1"
  while [ "$u" != "/" ]; do
    case "$u" in
      */) u="${u%/}" ;;
      *) break ;;
    esac
  done
  case "$u" in
    *.git) u="${u%.git}" ;;
  esac
  while [ "$u" != "/" ]; do
    case "$u" in
      */) u="${u%/}" ;;
      *) break ;;
    esac
  done
  printf '%s' "$u"
}

OS_RAW="$(uname -s 2>/dev/null || echo unknown)"
case "$OS_RAW" in
  Darwin) OS_NAME="macos" ;;
  Linux)  OS_NAME="linux" ;;
  *)      OS_NAME="unix" ;;
esac

printf '%s// tinderbox%s  %s[%s]%s\n' "${C_BOLD}${C_BRIGHT}" "$C_RESET" "$C_MUTED" "$OS_NAME" "$C_RESET"
printf '%sa shared context layer for your agents%s\n' "$C_MUTED" "$C_RESET"
printf '%s----------------------------------------%s\n' "$C_DIM" "$C_RESET"

say_section "checks"

if ! command -v git >/dev/null 2>&1; then
  say_err "git is not installed"
  if [ "$OS_NAME" = "macos" ]; then
    say_hint "install with: xcode-select --install  (or: brew install git)"
  else
    say_hint "install with your package manager, e.g.: sudo apt install git"
  fi
  exit 1
fi
say_ok "git found"

if ! command -v python3 >/dev/null 2>&1; then
  say_err "python3 (3.10+) is required"
  if [ "$OS_NAME" = "macos" ]; then
    say_hint "install with: brew install python@3.12"
  else
    say_hint "install with your package manager, e.g.: sudo apt install python3"
  fi
  exit 1
fi

if ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)' >/dev/null 2>&1; then
  PY_VER="$(python3 -c 'import sys; print("%d.%d.%d" % sys.version_info[:3])' 2>/dev/null || echo "unknown")"
  say_err "python 3.10+ is required (found $PY_VER)"
  if [ "$OS_NAME" = "macos" ]; then
    say_hint "install a newer python with: brew install python@3.12"
  else
    say_hint "install python 3.10+ via your package manager or: uv python install 3.12"
  fi
  exit 1
fi
PY_VER="$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
say_ok "python $PY_VER found"

# Resolve paths to clean absolute paths with no trailing slashes
INSTALL_DIR="$(python3 -c 'import os, sys; print(os.path.abspath(os.path.expanduser(sys.argv[1])))' "$INSTALL_DIR")"
BIN_DIR="$(python3 -c 'import os, sys; print(os.path.abspath(os.path.expanduser(sys.argv[1])))' "$BIN_DIR")"

say_section "install"

clone_repo() {
  mkdir -p "$(dirname "$INSTALL_DIR")"
  if git clone --quiet --branch "$REF" "$REPO" "$INSTALL_DIR" 2>/dev/null; then
    return 0
  fi
  rm -rf "$INSTALL_DIR"
  git clone --quiet "$REPO" "$INSTALL_DIR"
  git -C "$INSTALL_DIR" -c advice.detachedHead=false checkout --quiet "$REF"
}

redact_url() {
  printf '%s' "$1" | sed -E 's#^([a-zA-Z][a-zA-Z0-9+.-]*://)[^/@]+@#\1#'
}

if [ -e "$INSTALL_DIR/.git" ]; then
  ORIGIN_URL="$(git -C "$INSTALL_DIR" remote get-url origin 2>/dev/null || true)"
  NORM_ORIGIN="$(normalize_repo "$ORIGIN_URL")"
  NORM_REPO="$(normalize_repo "$REPO")"
  if [ -z "$ORIGIN_URL" ] || [ "$NORM_ORIGIN" != "$NORM_REPO" ]; then
    SAFE_ORIGIN="$(redact_url "${ORIGIN_URL:-none}")"
    say_err "existing git checkout in $INSTALL_DIR points to a different origin ($SAFE_ORIGIN), aborting"
    say_hint "move $INSTALL_DIR aside, or pass --dir PATH to install elsewhere"
    exit 1
  else
    DIRTY="$(git -C "$INSTALL_DIR" status --porcelain 2>/dev/null || true)"
    if [ -n "$DIRTY" ]; then
      say_warn "local changes in $INSTALL_DIR, keeping your checkout as-is"
    else
      if git -C "$INSTALL_DIR" fetch --quiet origin "$REF" 2>/dev/null; then
        UPDATED=0
        if git -C "$INSTALL_DIR" checkout --quiet "$REF" 2>/dev/null; then
          if git -C "$INSTALL_DIR" merge --ff-only --quiet FETCH_HEAD 2>/dev/null; then
            UPDATED=1
          fi
        elif git -C "$INSTALL_DIR" -c advice.detachedHead=false checkout --quiet FETCH_HEAD 2>/dev/null; then
          UPDATED=1
        fi
        if [ "$UPDATED" = 1 ]; then
          say_ok "updated $INSTALL_DIR ($REF)"
        else
          say_warn "could not fast-forward $INSTALL_DIR to $REF, keeping existing checkout"
        fi
      else
        say_warn "could not fetch updates from origin, keeping existing checkout"
      fi
    fi
  fi
elif [ -e "$INSTALL_DIR" ] || [ -L "$INSTALL_DIR" ]; then
  BACKUP_DIR="${INSTALL_DIR}.bak.$(date +%Y%m%d-%H%M%S)"
  mv "$INSTALL_DIR" "$BACKUP_DIR"
  say_warn "moved existing non-git path to $BACKUP_DIR"
  clone_repo
  say_ok "cloned into $INSTALL_DIR"
else
  clone_repo
  say_ok "cloned into $INSTALL_DIR"
fi

TARGET_TB="$INSTALL_DIR/bin/tb"
if [ ! -f "$TARGET_TB" ]; then
  say_err "expected $TARGET_TB but it was not found in the checkout"
  exit 1
fi
chmod +x "$TARGET_TB" 2>/dev/null || true

mkdir -p "$BIN_DIR"
LINK_TB="$BIN_DIR/tb"

if [ -L "$LINK_TB" ]; then
  CURRENT_TARGET="$(readlink "$LINK_TB" 2>/dev/null || true)"
  if [ "$CURRENT_TARGET" != "$TARGET_TB" ]; then
    rm -f "$LINK_TB"
    ln -s "$TARGET_TB" "$LINK_TB"
  fi
elif [ -e "$LINK_TB" ]; then
  BACKUP_TB="${LINK_TB}.bak.$(date +%Y%m%d-%H%M%S)"
  mv "$LINK_TB" "$BACKUP_TB"
  say_warn "backed up existing $LINK_TB to $BACKUP_TB"
  ln -s "$TARGET_TB" "$LINK_TB"
else
  ln -s "$TARGET_TB" "$LINK_TB"
fi
say_ok "linked $LINK_TB -> $TARGET_TB"

ON_PATH=0
case ":${PATH:-}:" in
  *":$BIN_DIR:"*) ON_PATH=1 ;;
esac

# Wire every installed shell (sh, bash, zsh, fish), even when this one already
# has the directory: distros usually add ~/.local/bin in ~/.profile, which fish
# never reads, so a bash PATH says nothing about fish.
say_section "path"
WIRED=""
if [ "$MODIFY_PATH" = 1 ]; then
  WIRED="$(python3 "$INSTALL_DIR/cli/shellpath.py" "$BIN_DIR" 2>/dev/null || true)"
fi
if [ -n "$WIRED" ]; then
  TAB="$(printf '\t')"
  printf '%s\n' "$WIRED" | while IFS="$TAB" read -r state shell file; do
    case "$state" in
      added|updated) say_ok "$shell: added $BIN_DIR to PATH in $file" ;;
      kept) say_ok "$shell: $file already sets PATH" ;;
      *) say_warn "$shell: could not update $file ($state)" ;;
    esac
  done
  if [ "$ON_PATH" = 0 ]; then
    say_hint "open a new terminal to pick it up, or run $LINK_TB directly"
  fi
elif [ "$ON_PATH" = 1 ]; then
  say_ok "$BIN_DIR is on PATH"
else
  say_warn "$BIN_DIR is not on your PATH yet"
  DEFAULT_BIN_ABS="$(python3 -c 'import os; print(os.path.abspath(os.path.expanduser("~/.local/bin")))')"
  if [ "$BIN_DIR" = "$DEFAULT_BIN_ABS" ]; then
    DISPLAY_BIN='$HOME/.local/bin'
  else
    DISPLAY_BIN="$BIN_DIR"
  fi
  case "${SHELL:-}" in
    */zsh)
      say_hint "add it with: echo 'export PATH=\"$DISPLAY_BIN:\$PATH\"' >> ~/.zshenv"
      ;;
    */fish)
      say_hint "add it with: fish_add_path $BIN_DIR"
      ;;
    */nu)
      say_hint "add it with: \$env.PATH = (\$env.PATH | prepend '$BIN_DIR')  in your nushell env.nu"
      ;;
    */bash)
      if [ "$OS_NAME" = "macos" ] && [ -f "$HOME/.bash_profile" ] && [ ! -f "$HOME/.bashrc" ]; then
        say_hint "add it with: echo 'export PATH=\"$DISPLAY_BIN:\$PATH\"' >> ~/.bash_profile && source ~/.bash_profile"
      else
        say_hint "add it with: echo 'export PATH=\"$DISPLAY_BIN:\$PATH\"' >> ~/.bashrc && source ~/.bashrc"
      fi
      ;;
    *)
      say_hint "add this to your shell rc: export PATH=\"$DISPLAY_BIN:\$PATH\""
      ;;
  esac
fi
if [ -n "$WIRED" ] && command -v nu >/dev/null 2>&1; then
  say_hint "nushell: add \$env.PATH = (\$env.PATH | prepend '$BIN_DIR') to env.nu"
fi

if [ "$ON_PATH" = 1 ]; then
  RUN_LABEL="tb"
else
  RUN_LABEL="$LINK_TB"
fi

say_section "setup"

if [ "$NO_SETUP" = 1 ]; then
  say_info "skipped guided setup (--no-setup)"
  say_next "run: $RUN_LABEL setup"
  exit 0
fi

export TINDERBOX_BIN_DIR="$BIN_DIR"
if [ "$MODIFY_PATH" = 0 ]; then
  export TINDERBOX_NO_MODIFY_PATH=1
fi

if [ "$DEFAULTS" = 1 ]; then
  exec "$LINK_TB" setup --defaults
fi

if [ -t 0 ] && [ -t 1 ]; then
  exec "$LINK_TB" setup
elif [ -t 1 ] && ( : </dev/tty && : >/dev/tty ) 2>/dev/null; then
  exec "$LINK_TB" setup </dev/tty
else
  say_info "non-interactive shell, skipping guided setup"
  say_next "run: $RUN_LABEL setup  (or: $RUN_LABEL setup --defaults)"
fi
