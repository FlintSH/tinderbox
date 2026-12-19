"""Put the tb bin directory on PATH for every shell a person might open.

Distros usually add ~/.local/bin through ~/.profile, which bash and zsh read
and fish never does, so a bash-only check leaves fish (and custom --bin-dir
installs) without tb. Agents also start login shells (`bash -lc`, `zsh -lc`,
`fish -lc`), so the snippets go in files those read, not only interactive rc
files. Every write is a marked, idempotent block that only prepends the
directory when it is missing.

Runs standalone too, so install.sh can call it before tb setup:
    python3 cli/shellpath.py BIN_DIR [--dry-run]
"""

import os
import sys
from pathlib import Path

BEGIN = "# >>> tinderbox path >>>"
END = "# <<< tinderbox path <<<"
OPT_OUT = "TINDERBOX_NO_MODIFY_PATH"


def _display(bin_dir: Path, home: Path) -> str:
    """$HOME-relative form for rc files, so a moved or synced home still works."""
    try:
        return "$HOME/" + bin_dir.relative_to(home).as_posix()
    except ValueError:
        return bin_dir.as_posix()


def _quote_sh(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"', '\\"').replace("`", "\\`")


def posix_block(path: str) -> str:
    p = _quote_sh(path)
    return (
        f"{BEGIN}\n"
        f'case ":$PATH:" in *":{p}:"*) ;; *) export PATH="{p}:$PATH" ;; esac\n'
        f"{END}\n"
    )


def fish_block(path: str) -> str:
    p = _quote_sh(path)
    # contains/set -gx work on every fish release; fish_add_path needs 3.2+.
    return (
        f"{BEGIN}\n"
        f'if not contains -- "{p}" $PATH\n'
        f'    set -gx PATH "{p}" $PATH\n'
        f"end\n"
        f"{END}\n"
    )


def _has(shell: str, env: dict) -> bool:
    if os.path.basename(env.get("SHELL", "")) == shell:
        return True
    for d in env.get("PATH", "").split(os.pathsep):
        exe = os.path.join(d, shell)
        if d and os.path.isfile(exe) and os.access(exe, os.X_OK):
            return True
    return False


def targets(home: Path, env: dict | None = None, platform: str | None = None) -> list[tuple[str, Path, str]]:
    """(shell, file, kind) for each shell config that should carry the block."""
    env = dict(os.environ) if env is None else env
    platform = platform or sys.platform
    out: list[tuple[str, Path, str]] = []
    # sh, dash, ksh and login bash (without a bash_profile) all read ~/.profile.
    out.append(("sh", home / ".profile", "posix"))
    if _has("bash", env) or (home / ".bashrc").exists():
        out.append(("bash", home / ".bashrc", "posix"))
        # A bash_profile shadows ~/.profile for login shells; macOS Terminal
        # opens login shells, so make one there.
        if (home / ".bash_profile").exists() or platform == "darwin":
            out.append(("bash", home / ".bash_profile", "posix"))
    if _has("zsh", env) or (home / ".zshrc").exists():
        zdot = Path(env.get("ZDOTDIR") or home)
        # .zshenv is read by every zsh, login or not, interactive or not.
        out.append(("zsh", zdot / ".zshenv", "posix"))
    xdg = Path(env.get("XDG_CONFIG_HOME") or home / ".config")
    if _has("fish", env) or (xdg / "fish").is_dir():
        out.append(("fish", xdg / "fish/conf.d/tinderbox.fish", "fish"))
    return out


def _upsert(file: Path, block: str, dry_run: bool) -> str:
    text = file.read_text(encoding="utf-8") if file.is_file() else ""
    if BEGIN in text and END in text:
        start = text.index(BEGIN)
        stop = text.index(END, start) + len(END)
        if stop < len(text) and text[stop] == "\n":
            stop += 1
        if text[start:stop] == block:
            return "kept"
        new = text[:start] + block + text[stop:]
        state = "updated"
    else:
        sep = "" if not text or text.endswith("\n") else "\n"
        new = text + sep + ("\n" if text else "") + block
        state = "added"
    if not dry_run:
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(new, encoding="utf-8")
    return state


def ensure(
    bin_dir: Path | str,
    home: Path | str | None = None,
    env: dict | None = None,
    dry_run: bool = False,
    platform: str | None = None,
) -> list[dict[str, str]]:
    """Write the PATH block for each shell. Returns one result per file."""
    env = dict(os.environ) if env is None else env
    if env.get(OPT_OUT, "").strip() not in ("", "0"):
        return []
    home = Path(home) if home is not None else Path.home()
    if home.resolve() != Path.home().resolve():
        # A sandbox home (tests, tb setup --home) must not follow the real
        # user's config dirs out of it.
        env = {k: v for k, v in env.items() if k not in ("XDG_CONFIG_HOME", "ZDOTDIR")}
    bin_dir = Path(bin_dir).expanduser()
    shown = _display(bin_dir, home)
    results = []
    for shell, file, kind in targets(home, env, platform):
        block = fish_block(shown) if kind == "fish" else posix_block(shown)
        try:
            state = _upsert(file, block, dry_run)
        except OSError as exc:
            state = f"failed: {exc.strerror or exc}"
        results.append({"shell": shell, "file": str(file), "state": state})
    return results


def summary(results: list[dict[str, str]]) -> str:
    shells = []
    for r in results:
        if not r["state"].startswith("failed") and r["shell"] not in shells:
            shells.append(r["shell"])
    return ", ".join(shells)


def main(argv: list[str]) -> int:
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 1:
        print("usage: shellpath.py BIN_DIR [--dry-run]", file=sys.stderr)
        return 2
    home = Path.home()
    for r in ensure(args[0], dry_run="--dry-run" in argv):
        file = r["file"]
        if file.startswith(str(home) + os.sep):
            file = "~" + file[len(str(home)):]
        print(f"{r['state']}\t{r['shell']}\t{file}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
