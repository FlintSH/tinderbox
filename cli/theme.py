"""fl1nt-styled terminal theme, prompt helpers, and CLI renderers for tinderbox.

Pure Python 3.10+ stdlib, zero external dependencies, cross-platform across
Linux, macOS, and Windows.
"""

from __future__ import annotations

import argparse
import getpass
import os
import re
import shutil
import sys
from typing import Any, Iterable, Sequence

# Exact verified fl1nt palette (RGB, 256-color fallback, 16-color fallback).
PALETTE: dict[str, tuple[tuple[int, int, int], int, int]] = {
    "primary": ((134, 124, 255), 105, 35),         # #867cff
    "primary_dim": ((107, 99, 204), 62, 35),       # #6b63cc
    "primary_bright": ((164, 153, 255), 141, 95),  # #a499ff
    "secondary": ((255, 105, 180), 205, 95),       # #ff69b4
    "accent": ((0, 255, 255), 51, 96),             # #00ffff
    "success": ((0, 255, 65), 47, 92),             # #00ff41
    "warning": ((255, 170, 0), 214, 93),           # #ffaa00
    "error": ((255, 68, 68), 203, 91),             # #ff4444
    "text": ((255, 255, 255), 231, 97),            # #ffffff
    "text_dim": ((207, 207, 207), 252, 37),        # #cfcfcf
    "muted": ((153, 153, 153), 246, 90),           # #999999
}

HEX_PALETTE: dict[str, str] = {
    name: f"#{r:02x}{g:02x}{b:02x}" for name, ((r, g, b), _, _) in PALETTE.items()
}

_COLOR_ALIASES: dict[str, str] = {
    "ok": "success",
    "warn": "warning",
    "err": "error",
    "dim": "muted",
    "info": "accent",
    "skip": "muted",
}

_UTF8_GLYPHS: dict[str, str] = {
    "tl": "\u256d",       # ╭
    "tr": "\u256e",       # ╮
    "bl": "\u2570",       # ╰
    "br": "\u256f",       # ╯
    "h": "\u2500",        # ─
    "v": "\u2502",        # │
    "ok": "\u2713",       # ✓
    "warn": "!",
    "err": "\u2717",      # ✗
    "skip": "\u00b7",     # ·
    "info": "\u203a",     # ›
    "prompt": "\u276f",   # ❯
    "bullet": "\u00b7",   # ·
    "arrow": "\u2192",    # →
    "checked": "\u25cf",  # ●
    "unchecked": "\u25cb",# ○
}

_ASCII_GLYPHS: dict[str, str] = {
    "tl": "+",
    "tr": "+",
    "bl": "+",
    "br": "+",
    "h": "-",
    "v": "|",
    "ok": "+",
    "warn": "!",
    "err": "x",
    "skip": "-",
    "info": ">",
    "prompt": ">",
    "bullet": "-",
    "arrow": "->",
    "checked": "*",
    "unchecked": " ",
}

_ANSI_RE = re.compile(
    r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)"
)

_AGENT_ENV_VARS: tuple[str, ...] = (
    "T3CODE_THREAD_ID",
    "OPENCODE_SESSION_ID",
    "CLAUDECODE",
    "CLAUDE_CODE_ENTRYPOINT",
    "CODEX_THREAD_ID",
    "CODEX_SANDBOX",
    "ANTIGRAVITY_AGENT",
    "ANTIGRAVITY_SESSION",
)

_WINDOWS_ANSI_STATE: bool | None = None


def enable_windows_ansi() -> bool:
    """Enable virtual terminal ANSI processing on Windows consoles.

    Safe no-op on non-Windows platforms. Returns True when ANSI processing
    is available, False otherwise.
    """
    global _WINDOWS_ANSI_STATE
    if sys.platform != "win32":
        return True
    if _WINDOWS_ANSI_STATE is not None:
        return _WINDOWS_ANSI_STATE
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        enable_vt = 0x0004
        ok = False
        for handle_id in (-11, -12):  # STD_OUTPUT_HANDLE, STD_ERROR_HANDLE
            handle = kernel32.GetStdHandle(handle_id)
            if not handle or handle == -1:
                continue
            mode = ctypes.c_uint32()
            if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                if mode.value & enable_vt:
                    ok = True
                elif kernel32.SetConsoleMode(handle, mode.value | enable_vt):
                    ok = True
        _WINDOWS_ANSI_STATE = ok
        return ok
    except Exception:
        _WINDOWS_ANSI_STATE = False
        return False


def _truthy_env(name: str) -> bool:
    val = os.environ.get(name, "").strip().lower()
    return val not in ("", "0", "false", "no", "off")


def _stream_or_stdout(stream: Any) -> Any:
    return sys.stdout if stream is None else stream


def _is_tty(stream: Any) -> bool:
    try:
        return bool(stream is not None and hasattr(stream, "isatty") and stream.isatty())
    except Exception:
        return False


def supports_utf8(stream: Any = None) -> bool:
    """Return True when stream encoding can safely emit UTF-8 box/status glyphs."""
    if _truthy_env("TB_ASCII"):
        return False
    target = _stream_or_stdout(stream)
    enc = getattr(target, "encoding", None)
    if not enc:
        enc = sys.getdefaultencoding() or ""
    return "utf" in enc.lower()


def glyphs(stream: Any = None) -> dict[str, str]:
    """Return UTF-8 or ASCII glyph table matching the target stream."""
    return _UTF8_GLYPHS if supports_utf8(stream) else _ASCII_GLYPHS


def color_mode(stream: Any = None) -> str:
    """Detect terminal color depth: 'truecolor', '256', '16', or 'none'."""
    # Explicit disable always wins.
    if os.environ.get("NO_COLOR"):
        return "none"
    if _truthy_env("TB_NO_COLOR"):
        return "none"

    tb_color = os.environ.get("TB_COLOR", "").strip().lower()
    force_color = os.environ.get("FORCE_COLOR", "").strip().lower()

    if tb_color in ("0", "false", "no", "none", "never", "off"):
        return "none"
    if force_color in ("0", "false", "no", "none", "off"):
        return "none"

    forced_depth: str | None = None
    if tb_color in ("truecolor", "24bit", "rgb"):
        return "truecolor"
    if tb_color == "256":
        return "256"
    if tb_color == "16":
        return "16"
    if tb_color in ("1", "true", "yes", "always", "on"):
        forced_depth = "auto"

    if force_color in ("3", "truecolor", "24bit"):
        return "truecolor"
    if force_color in ("2", "256"):
        return "256"
    if force_color in ("1", "true", "yes", "always", "on", "16"):
        forced_depth = forced_depth or ("16" if force_color == "16" else "auto")

    term = os.environ.get("TERM", "").strip().lower()
    if forced_depth is None:
        if term == "dumb":
            return "none"
        target = _stream_or_stdout(stream)
        if not _is_tty(target):
            return "none"
        if sys.platform == "win32":
            vt_ok = enable_windows_ansi()
            if not vt_ok and not (
                os.environ.get("WT_SESSION")
                or os.environ.get("ANSICON")
                or os.environ.get("ConEmuANSI") == "ON"
                or os.environ.get("TERM_PROGRAM")
            ):
                return "none"
    elif forced_depth != "auto":
        return forced_depth

    colorterm = os.environ.get("COLORTERM", "").strip().lower()
    term_program = os.environ.get("TERM_PROGRAM", "").strip().lower()

    if "truecolor" in colorterm or "24bit" in colorterm:
        return "truecolor"
    if (
        os.environ.get("WT_SESSION")
        or os.environ.get("KITTY_WINDOW_ID")
        or term_program
        in ("iterm.app", "wezterm", "vscode", "ghostty", "hyper", "rio", "alacritty")
        or "kitty" in term
        or "direct" in term
    ):
        return "truecolor"
    if "256color" in term or "256" in colorterm:
        return "256"
    return "16"


def in_agent_env() -> bool:
    """Return True when running inside a known coding agent environment."""
    return any(os.environ.get(var, "").strip() for var in _AGENT_ENV_VARS)


def use_pretty(
    cmd: str | None,
    action: str | None = None,
    force_json: bool = False,
    force_pretty: bool = False,
    out_stream: Any = None,
) -> bool:
    """Decide whether CLI output should use fl1nt human formatting or JSON.

    Always returns False (JSON) inside agent environments (T3, OpenCode,
    Claude Code, Codex, Antigravity) unless force_pretty=True is passed.
    """
    del action  # reserved for action-specific overrides
    if force_json:
        return False
    if force_pretty:
        return True

    if in_agent_env():
        return False

    tb_format = os.environ.get("TB_FORMAT", "").strip().lower()
    if tb_format == "json":
        return False
    if tb_format == "pretty":
        return True

    target_out = _stream_or_stdout(out_stream)
    stdout_tty = _is_tty(target_out)
    if not stdout_tty:
        return False
    if os.environ.get("TERM", "").strip().lower() == "dumb":
        return False
    if os.environ.get("CI"):
        return cmd == "setup" and _is_tty(sys.stdin) and stdout_tty
    return True


def is_interactive_pretty(
    force_json: bool = False,
    force_pretty: bool = False,
    in_stream: Any = None,
    out_stream: Any = None,
) -> bool:
    """Single shared decision for interactive styled prompts (e.g. `tb setup`)."""
    if force_json:
        return False
    if in_stream is not None:
        if force_pretty:
            return True
        return os.environ.get("TB_FORMAT", "").strip().lower() != "json"
    if not _is_tty(sys.stdin):
        return False
    return use_pretty(
        "setup",
        force_json=force_json,
        force_pretty=force_pretty,
        out_stream=out_stream,
    )


def strip_ansi(text: Any) -> str:
    """Remove ANSI CSI/OSC escape sequences from text."""
    return _ANSI_RE.sub("", str(text))


def visible_len(text: Any) -> int:
    """Return printable character length ignoring ANSI escape sequences."""
    return len(strip_ansi(text))


def _resolve_color(color: str | tuple[int, int, int] | None, mode: str) -> str | None:
    if color is None or mode == "none":
        return None
    if isinstance(color, tuple) and len(color) == 3:
        r, g, b = color
        if mode == "truecolor":
            return f"38;2;{r};{g};{b}"
        if mode == "256":
            return f"38;5;{_rgb_to_256(r, g, b)}"
        return "37"

    name = str(color).strip().lower()
    name = _COLOR_ALIASES.get(name, name)
    if name in PALETTE:
        (r, g, b), c256, c16 = PALETTE[name]
        if mode == "truecolor":
            return f"38;2;{r};{g};{b}"
        if mode == "256":
            return f"38;5;{c256}"
        return str(c16)

    if name.startswith("#") and len(name) == 7:
        try:
            r, g, b = int(name[1:3], 16), int(name[3:5], 16), int(name[5:7], 16)
        except ValueError:
            return None
        if mode == "truecolor":
            return f"38;2;{r};{g};{b}"
        if mode == "256":
            return f"38;5;{_rgb_to_256(r, g, b)}"
        return "37"
    return None


def _rgb_to_256(r: int, g: int, b: int) -> int:
    if r == g == b:
        if r < 8:
            return 16
        if r > 248:
            return 231
        return round(((r - 8) / 247) * 24) + 232
    ri = round(r / 255 * 5)
    gi = round(g / 255 * 5)
    bi = round(b / 255 * 5)
    return 16 + 36 * ri + 6 * gi + bi


def style(
    text: Any,
    color: str | tuple[int, int, int] | None = None,
    bold: bool = False,
    dim: bool = False,
    underline: bool = False,
    stream: Any = None,
) -> str:
    """Apply fl1nt ANSI styling when stream supports color, else plain text."""
    s = str(text)
    mode = color_mode(stream)
    if mode == "none":
        return s
    codes: list[str] = []
    if bold:
        codes.append("1")
    if dim:
        codes.append("2")
    if underline:
        codes.append("4")
    fg = _resolve_color(color, mode)
    if fg:
        codes.append(fg)
    if not codes:
        return s
    return f"\033[{';'.join(codes)}m{s}\033[0m"


def rule(width: int = 56, stream: Any = None) -> str:
    """Thin dim-violet horizontal divider."""
    g = glyphs(stream)
    return style(g["h"] * max(1, width), "primary_dim", stream=stream)


def section(title: str, stream: Any = None) -> str:
    """fl1nt `// <title>` section header."""
    prefix = style("//", "primary_dim", stream=stream)
    heading = style(str(title).lower(), "primary", bold=True, stream=stream)
    return f"{prefix} {heading}"


def badge(label: str, tone: str = "primary", stream: Any = None) -> str:
    """Compact `[label]` pill styled in tone."""
    return style(f"[{label}]", tone, stream=stream)


def kv(
    key: str,
    value: Any,
    key_width: int = 14,
    tone: str = "text",
    stream: Any = None,
) -> str:
    """Aligned key/value readout line."""
    k = str(key)
    pad = max(1, key_width - len(k))
    key_s = style(k + (" " * pad), "muted", stream=stream)
    val_s = style(str(value), tone, stream=stream)
    return f"  {key_s} {val_s}"


def status_line(
    state: str,
    label: str,
    detail: str = "",
    stream: Any = None,
) -> str:
    """Single status row for ok, warn, err, skip, or info."""
    g = glyphs(stream)
    state_key = state if state in ("ok", "warn", "err", "skip", "info") else "info"
    tone_map = {
        "ok": "success",
        "warn": "warning",
        "err": "error",
        "skip": "muted",
        "info": "accent",
    }
    icon = style(g[state_key], tone_map[state_key], bold=(state_key in ("ok", "err", "warn")), stream=stream)
    label_tone = "muted" if state_key == "skip" else "text"
    out = f"  {icon} {style(label, label_tone, stream=stream)}"
    if detail:
        out += f"  {style(detail, 'text_dim', stream=stream)}"
    return out


def note(text: str, stream: Any = None) -> str:
    """Neutral informational line."""
    g = glyphs(stream)
    return f"{style(g['info'], 'accent', stream=stream)} {style(text, 'text_dim', stream=stream)}"


def warn(text: str, stream: Any = None) -> str:
    """Warning callout line."""
    return f"{style('[warn]', 'warning', bold=True, stream=stream)} {style(text, 'text', stream=stream)}"


def err(text: str, stream: Any = None) -> str:
    """Error callout line."""
    return f"{style('[err]', 'error', bold=True, stream=stream)} {style(text, 'text', stream=stream)}"


def hint(text: str, stream: Any = None) -> str:
    """Subtle muted tip line."""
    g = glyphs(stream)
    return f"{style(g['bullet'], 'muted', stream=stream)} {style(text, 'muted', stream=stream)}"


def banner(
    title: str = "tinderbox",
    subtitle: str | None = None,
    meta: dict[str, Any] | Sequence[tuple[str, Any]] | None = None,
    stream: Any = None,
) -> str:
    """Compact fl1nt header: `// title`, optional subtitle, `[k] v` pills, and rule."""
    lines = [
        f"{style('//', 'primary_dim', stream=stream)} "
        f"{style(str(title).lower(), 'primary_bright', bold=True, stream=stream)}"
    ]
    if subtitle:
        lines.append(f"  {style(str(subtitle).lower(), 'text_dim', stream=stream)}")
    if meta:
        items = list(meta.items()) if isinstance(meta, dict) else list(meta)
        pills = [
            f"{style(f'[{k}]', 'primary_dim', stream=stream)} {style(str(v), 'text_dim', stream=stream)}"
            for k, v in items
        ]
        if pills:
            lines.append("  " + "  ".join(pills))
    width = max(44, min(72, max(visible_len(line) for line in lines) + 4))
    lines.append(rule(width=width, stream=stream))
    return "\n".join(lines)


def _wrap_ansi_line(line: str, width: int) -> list[str]:
    """Wrap a plain or ANSI-styled line to visible width without breaking escape codes."""
    if width <= 0 or visible_len(line) <= width:
        return [line]

    tokens: list[tuple[str, str]] = []
    pos = 0
    for match in _ANSI_RE.finditer(line):
        if match.start() > pos:
            for ch in line[pos : match.start()]:
                tokens.append(("ch", ch))
        tokens.append(("ansi", match.group(0)))
        pos = match.end()
    if pos < len(line):
        for ch in line[pos:]:
            tokens.append(("ch", ch))

    plain = strip_ansi(line)
    lead_spaces = len(plain) - len(plain.lstrip(" "))
    cont_indent = " " * min(lead_spaces, max(0, width // 4))

    def update_ansi(seq: str, state: list[str]) -> None:
        if seq in ("\x1b[0m", "\x1b[m"):
            state.clear()
        elif seq.startswith("\x1b[") and seq.endswith("m"):
            state.append(seq)

    out: list[str] = []
    cur: list[str] = []
    cur_vis = 0
    has_content = False
    active_ansi: list[str] = []
    last_break: tuple[int, list[str], int] | None = None

    i = 0
    n = len(tokens)
    while i < n:
        kind, val = tokens[i]
        if kind == "ansi":
            cur.append(val)
            update_ansi(val, active_ansi)
            i += 1
            continue

        if cur_vis >= width:
            if val == " ":
                part = "".join(cur).rstrip(" ")
                if active_ansi:
                    part += "\x1b[0m"
                out.append(part)
                cur = ([cont_indent] if cont_indent else []) + list(active_ansi)
                cur_vis = len(cont_indent)
                has_content = False
                last_break = None
                i += 1
                while i < n and tokens[i][0] == "ch" and tokens[i][1] == " ":
                    i += 1
                continue
            if last_break is not None:
                cut_idx, break_ansi, next_i = last_break
                part = "".join(cur[:cut_idx]).rstrip(" ")
                if break_ansi:
                    part += "\x1b[0m"
                out.append(part)
                active_ansi = list(break_ansi)
                cur = ([cont_indent] if cont_indent else []) + list(active_ansi)
                cur_vis = len(cont_indent)
                has_content = False
                last_break = None
                i = next_i
                while i < n and tokens[i][0] == "ch" and tokens[i][1] == " ":
                    i += 1
                continue
            part = "".join(cur)
            if active_ansi:
                part += "\x1b[0m"
            out.append(part)
            cur = ([cont_indent] if cont_indent else []) + list(active_ansi)
            cur_vis = len(cont_indent)
            has_content = False
            last_break = None
            continue

        if val == " " and has_content:
            last_break = (len(cur), list(active_ansi), i + 1)
        elif val != " ":
            has_content = True

        cur.append(val)
        cur_vis += 1
        i += 1

    if has_content or not out:
        part = "".join(cur)
        if active_ansi and not part.endswith("\x1b[0m"):
            part += "\x1b[0m"
        out.append(part)
    return out


def box(
    lines: str | Iterable[str],
    title: str | None = None,
    tone: str = "primary_dim",
    stream: Any = None,
) -> str:
    """Thin bordered container with ANSI-aware visible width padding and wrapping."""
    g = glyphs(stream)
    if isinstance(lines, str):
        raw_body = lines.splitlines() or [""]
    else:
        raw_body = [str(line) for line in lines] or [""]

    term_cols = shutil.get_terminal_size((80, 24)).columns
    # Box frame adds 4 visible columns ("│ " + " │"), keep total <= term_cols - 2
    max_inner = max(36, term_cols - 6)

    body: list[str] = []
    for line in raw_body:
        body.extend(_wrap_ansi_line(line, max_inner))

    inner = min(max_inner, max((visible_len(line) for line in body), default=0))
    title_str = str(title).lower() if title else None
    if title_str:
        max_title = max(1, max_inner - 2)
        if visible_len(title_str) > max_title:
            title_str = title_str[: max(1, max_title - 3)] + "..." if max_title > 3 else title_str[:max_title]
        inner = max(inner, visible_len(title_str) + 2)

    if title_str:
        title_vis = visible_len(title_str)
        rem = max(1, inner - title_vis - 1)
        top = (
            style(g["tl"] + g["h"] + " ", tone, stream=stream)
            + style(title_str, "primary_bright", bold=True, stream=stream)
            + style(" " + (g["h"] * rem) + g["tr"], tone, stream=stream)
        )
    else:
        top = style(g["tl"] + (g["h"] * (inner + 2)) + g["tr"], tone, stream=stream)

    v = style(g["v"], tone, stream=stream)
    middle = []
    for line in body:
        pad = max(0, inner - visible_len(line))
        middle.append(f"{v} {line}{' ' * pad} {v}")

    bottom = style(g["bl"] + (g["h"] * (inner + 2)) + g["br"], tone, stream=stream)
    return "\n".join([top, *middle, bottom])


# ---------------------------------------------------------------------------
# Interactive prompt helpers
# ---------------------------------------------------------------------------


def _write_out(text: str, out_stream: Any = None) -> None:
    target = _stream_or_stdout(out_stream)
    target.write(text)
    if hasattr(target, "flush"):
        target.flush()


def _read_response(
    prompt_str: str,
    secret: bool = False,
    in_stream: Any = None,
    out_stream: Any = None,
) -> tuple[str, bool]:
    """Read one line of input. Returns (value, hit_eof)."""
    if secret and in_stream is None and _is_tty(sys.stdin):
        try:
            if out_stream is not None and _is_tty(out_stream):
                try:
                    return getpass.getpass(prompt_str, stream=out_stream), False
                except (TypeError, OSError):
                    pass
            return getpass.getpass(prompt_str), False
        except EOFError:
            return "", True

    if in_stream is not None or out_stream is not None:
        _write_out(prompt_str, out_stream)
        src = sys.stdin if in_stream is None else in_stream
        line = src.readline()
        if line == "":
            return "", True
        return line.rstrip("\r\n"), False

    try:
        return input(prompt_str), False
    except EOFError:
        return "", True


def _normalize_options(
    options: Sequence[tuple[Any, ...]],
) -> list[tuple[Any, str, str]]:
    out: list[tuple[Any, str, str]] = []
    for opt in options:
        if len(opt) >= 3:
            out.append((opt[0], str(opt[1]), str(opt[2] or "")))
        elif len(opt) == 2:
            out.append((opt[0], str(opt[1]), ""))
        else:
            out.append((opt[0], str(opt[0]), ""))
    return out


def ask_confirm(
    prompt: str,
    default: bool = True,
    hint: str | None = None,
    in_stream: Any = None,
    out_stream: Any = None,
) -> bool:
    """Ask a lowercase yes/no question with a clearly marked default."""
    target = _stream_or_stdout(out_stream)
    g = glyphs(target)
    suffix = "[Y/n]" if default else "[y/N]"
    if hint:
        _write_out(f"  {style(hint, 'muted', stream=target)}\n", target)
    caret = style(g["prompt"], "accent", bold=True, stream=target)
    tag = style(suffix, "primary_dim", stream=target)
    q = style(prompt, "text", stream=target)
    prompt_line = f"{caret} {q} {tag}: "

    while True:
        raw, eof = _read_response(prompt_line, in_stream=in_stream, out_stream=out_stream)
        val = raw.strip().lower()
        if eof and not val:
            return False
        if not val:
            return bool(default)
        if val in ("y", "yes", "true", "1"):
            return True
        if val in ("n", "no", "false", "0"):
            return False
        if eof:
            return False
        _write_out(f"  {style('enter y or n (or press enter for default)', 'muted', stream=target)}\n", target)


def ask_choice(
    prompt: str,
    options: Sequence[tuple[Any, ...]],
    default: int | Any = 0,
    hint: str | None = None,
    in_stream: Any = None,
    out_stream: Any = None,
) -> Any:
    """Single-choice numbered selector returning the selected option's value."""
    norm = _normalize_options(options)
    if not norm:
        raise ValueError("ask_choice requires at least one option")

    if isinstance(default, int) and 0 <= default < len(norm):
        default_idx = default
    else:
        default_idx = next((i for i, opt in enumerate(norm) if opt[0] == default), 0)

    target = _stream_or_stdout(out_stream)
    g = glyphs(target)
    _write_out(f"{section(prompt, stream=target)}\n", target)
    if hint:
        _write_out(f"  {style(hint, 'muted', stream=target)}\n", target)

    for idx, (val, label, desc) in enumerate(norm, start=1):
        is_def = (idx - 1) == default_idx
        num = style(f"{idx})", "primary_bright" if is_def else "primary_dim", bold=is_def, stream=target)
        lbl = style(label, "text", bold=is_def, stream=target)
        def_tag = f" {style('(default)', 'accent', stream=target)}" if is_def else ""
        _write_out(f"  {num} {lbl}{def_tag}\n", target)
        if desc:
            _write_out(f"     {style(desc, 'muted', stream=target)}\n", target)

    caret = style(g["prompt"], "accent", bold=True, stream=target)
    prompt_line = f"{caret} {style(f'choose [1-{len(norm)}, default {default_idx + 1}]', 'text_dim', stream=target)}: "

    by_value = {str(val).lower(): val for val, _, _ in norm}
    while True:
        raw, eof = _read_response(prompt_line, in_stream=in_stream, out_stream=out_stream)
        val = raw.strip()
        if not val:
            return norm[default_idx][0]
        if val.isdigit():
            pick = int(val)
            if 1 <= pick <= len(norm):
                return norm[pick - 1][0]
        if val.lower() in by_value:
            return by_value[val.lower()]
        if eof:
            return norm[default_idx][0]
        _write_out(
            f"  {style(f'pick a number from 1 to {len(norm)}, or press enter for default', 'muted', stream=target)}\n",
            target,
        )


def ask_multi(
    prompt: str,
    options: Sequence[tuple[Any, ...]],
    selected: Iterable[Any] | None = None,
    hint: str | None = None,
    in_stream: Any = None,
    out_stream: Any = None,
) -> list[Any]:
    """Multi-select toggle prompt returning selected values in option order."""
    norm = _normalize_options(options)
    if not norm:
        return []

    valid = {val for val, _, _ in norm}
    chosen = {val for val in (selected or ()) if val in valid}
    target = _stream_or_stdout(out_stream)
    g = glyphs(target)

    def render_list() -> None:
        _write_out(f"{section(prompt, stream=target)}\n", target)
        if hint:
            _write_out(f"  {style(hint, 'muted', stream=target)}\n", target)
        for idx, (val, label, desc) in enumerate(norm, start=1):
            on = val in chosen
            mark = style(
                f"[{g['checked']}]" if on else f"[{g['unchecked']}]",
                "success" if on else "muted",
                bold=on,
                stream=target,
            )
            num = style(f"{idx})", "primary_bright" if on else "primary_dim", stream=target)
            lbl = style(label, "text" if on else "text_dim", bold=on, stream=target)
            _write_out(f"  {num} {mark} {lbl}\n", target)
            if desc:
                _write_out(f"         {style(desc, 'muted', stream=target)}\n", target)

    render_list()
    caret = style(g["prompt"], "accent", bold=True, stream=target)
    tip = style("toggle numbers (e.g. 1 3), all, none, or enter to keep", "text_dim", stream=target)
    prompt_line = f"{caret} {tip}: "

    while True:
        raw, eof = _read_response(prompt_line, in_stream=in_stream, out_stream=out_stream)
        text = raw.strip().lower()
        if not text or text in ("done", "ok"):
            return [val for val, _, _ in norm if val in chosen]
        if text == "all":
            chosen = {val for val, _, _ in norm}
            if eof:
                return [val for val, _, _ in norm if val in chosen]
            render_list()
            continue
        if text == "none":
            chosen.clear()
            if eof:
                return []
            render_list()
            continue

        tokens = [t for t in re.split(r"[\s,]+", text) if t]
        bad = False
        toggled = False
        for tok in tokens:
            if tok.isdigit():
                idx = int(tok)
                if 1 <= idx <= len(norm):
                    val = norm[idx - 1][0]
                    if val in chosen:
                        chosen.remove(val)
                    else:
                        chosen.add(val)
                    toggled = True
                else:
                    bad = True
            else:
                match = next((v for v, _, _ in norm if str(v).lower() == tok), None)
                if match is not None:
                    if match in chosen:
                        chosen.remove(match)
                    else:
                        chosen.add(match)
                    toggled = True
                else:
                    bad = True

        if eof:
            return [val for val, _, _ in norm if val in chosen]
        if bad:
            _write_out(
                f"  {style(f'use numbers 1-{len(norm)}, all, none, or press enter', 'muted', stream=target)}\n",
                target,
            )
        elif toggled:
            render_list()


def ask_text(
    prompt: str,
    default: str = "",
    secret: bool = False,
    hint: str | None = None,
    in_stream: Any = None,
    out_stream: Any = None,
) -> str:
    """Ask for a single line of text, surfacing any default clearly."""
    target = _stream_or_stdout(out_stream)
    g = glyphs(target)
    if hint:
        _write_out(f"  {style(hint, 'muted', stream=target)}\n", target)
    caret = style(g["prompt"], "accent", bold=True, stream=target)
    q = style(prompt, "text", stream=target)
    if default:
        shown = "saved" if secret else default
        def_s = f" {style(f'[{shown}]', 'primary_dim', stream=target)}"
    else:
        def_s = ""
    prompt_line = f"{caret} {q}{def_s}: "
    raw, _ = _read_response(prompt_line, secret=secret, in_stream=in_stream, out_stream=out_stream)
    val = raw.strip()
    return val if val else default


# ---------------------------------------------------------------------------
# Themed CLI renderers
# ---------------------------------------------------------------------------


def _human_size(num: Any) -> str:
    try:
        n = float(num)
    except (TypeError, ValueError):
        return str(num)
    for unit in ("B", "KB", "MB", "GB"):
        if abs(n) < 1024 or unit == "GB":
            return f"{int(n)} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024.0
    return f"{n:.1f} GB"


def render_overview(version: str = "0.2.0", configured: bool = False, stream: Any = None) -> str:
    """Clean lowercase first-person overview shown when running `tb` with no args."""
    target = _stream_or_stdout(stream)
    state_label = "configured" if configured else "not set up yet"
    parts = [
        banner(
            title="tinderbox",
            subtitle="shared context layer for your agents",
            meta=[("v", version), ("state", state_label)],
            stream=target,
        ),
        "",
    ]
    if not configured:
        parts.append(
            note(
                "run `tb setup` to pick your harnesses, preference rules, and defaults.",
                stream=target,
            )
        )
        parts.append("")

    groups = [
        (
            "setup",
            [
                ("tb setup", "walk through harnesses, preferences, and defaults"),
                ("tb update", "check for or install a new tinderbox release"),
                ("tb doctor", "check installed agents, skills, and router health"),
                ("tb config show", "inspect your current tinderbox settings"),
            ],
        ),
        (
            "preferences",
            [
                ("tb learn list", "list active rules shared across your agents"),
                ("tb learn record", "record a correction or lasting preference"),
                ("tb learn history", "inspect saved preference observations"),
            ],
        ),
        (
            "workflow",
            [
                ("tb verify", "run named project checks and timings"),
                ("tb review", "local diff check or read-only pr snapshot"),
                ("tb handoff", "save or recall a private branch handoff"),
                ("tb share", "upload a deliverable and verify its link"),
            ],
        ),
        (
            "store",
            [
                ("tb db status", "check sqlite/postgres store and queued writes"),
                ("tb telemetry decisions", "show decisions recorded in this thread"),
            ],
        ),
    ]

    for heading, rows in groups:
        parts.append(section(heading, stream=target))
        for cmd_text, desc in rows:
            padded = cmd_text.ljust(24)
            parts.append(
                f"  {style(padded, 'accent', stream=target)} {style(desc, 'text_dim', stream=target)}"
            )
        parts.append("")

    parts.append(
        hint(
            "pass --json on any command for machine output, or tb <command> --help for flags.",
            stream=target,
        )
    )
    return "\n".join(parts)


def render_error(message: str, hint_text: str | None = None, stream: Any = None) -> str:
    """Clean fl1nt error output for stderr in pretty mode."""
    target = sys.stderr if stream is None else stream
    lines = [err(str(message), stream=target)]
    if hint_text:
        lines.append("  " + hint(str(hint_text), stream=target))
    return "\n".join(lines)


def _render_learn(action: str | None, data: Any, stream: Any) -> str:
    if isinstance(data, dict) and data.get("queued"):
        lines = [
            section("preferences", stream=stream),
            status_line("warn", f"queued {data['queued']}", str(data.get("reason") or ""), stream=stream),
        ]
        return "\n".join(lines)

    if action == "history":
        rows = data if isinstance(data, list) else []
        if not rows:
            return "\n".join([section("preference history", stream=stream), note("no observations recorded yet.", stream=stream)])
        lines = [section(f"preference history ({len(rows)})", stream=stream)]
        for row in rows:
            undone = bool(row.get("undone"))
            explicit = bool(row.get("explicit"))
            tag = badge("undone", "muted", stream=stream) if undone else (
                badge("explicit", "accent", stream=stream) if explicit else badge("obs", "primary_dim", stream=stream)
            )
            rid = style(f"#{row.get('id', '?')}", "muted", stream=stream)
            key = style(str(row.get("key", "")), "muted" if undone else "primary_bright", bold=not undone, stream=stream)
            scope = badge("global" if row.get("scope") == "global" else "project", "primary_dim", stream=stream)
            when = style(str(row.get("created") or ""), "muted", stream=stream)
            lines.append(f"  {rid} {tag} {scope} {key}  {when}".rstrip())
            if row.get("rule"):
                lines.append(f"      {style(row['rule'], 'muted' if undone else 'text_dim', stream=stream)}")
        return "\n".join(lines)

    if action == "overlaps":
        rows = data if isinstance(data, list) else []
        if not rows:
            return "\n".join([section("overlapping rules", stream=stream), note("no preference covers the same ground as another rule.", stream=stream)])
        lines = [section(f"overlapping rules ({len(rows)})", stream=stream)]
        for row in rows:
            lines.append(f"  {style(str(row.get('key', '')), 'primary_bright', bold=True, stream=stream)}")
            lines.append(f"    {style(str(row.get('rule', '')), 'text_dim', stream=stream)}")
            for hit in row.get("similar") or []:
                lines.append(f"    {badge(str(hit.get('source', '')), 'primary_dim', stream=stream)} {style(str(hit.get('rule', '')), 'muted', stream=stream)}")
        return "\n".join(lines)

    if action == "activity":
        rows = data if isinstance(data, list) else []
        if not rows:
            return "\n".join([section("thread activity", stream=stream), note("no preference events recorded in this thread.", stream=stream)])
        lines = [section(f"thread activity ({len(rows)})", stream=stream)]
        for row in rows:
            ev = str(row.get("event", "event"))
            ev_tone = "success" if ev in ("applied", "recorded", "restored") else ("warning" if ev == "undo" else "primary_dim")
            lines.append(
                f"  {badge(ev, ev_tone, stream=stream)} "
                f"{style(str(row.get('key', '')), 'primary_bright', bold=True, stream=stream)}  "
                f"{style(str(row.get('created') or ''), 'muted', stream=stream)}".rstrip()
            )
            if row.get("rule"):
                lines.append(f"    {style(row['rule'], 'text_dim', stream=stream)}")
        return "\n".join(lines)

    if action == "applied":
        rows = data if isinstance(data, list) else [data]
        lines = [section("preferences", stream=stream)]
        for row in rows:
            if isinstance(row, dict):
                lines.append(
                    status_line("ok", f"applied {row.get('key', '')}", str(row.get("rule") or ""), stream=stream)
                )
        return "\n".join(lines)

    # list / record / undo / restore
    rows = data if isinstance(data, list) else []
    label = f"preferences ({len(rows)} active)" if action == "list" else f"preferences ({action or 'list'})"
    if not rows:
        return "\n".join(
            [
                section("preferences", stream=stream),
                note("no active preferences yet. use `tb learn record` to save one.", stream=stream),
            ]
        )
    lines = [section(label, stream=stream)]
    for row in rows:
        if not isinstance(row, dict):
            lines.append(f"  {row}")
            continue
        active = bool(row.get("active", True))
        scope = "global" if row.get("scope") == "global" else "project"
        scope_badge = badge(scope, "primary_dim" if scope == "global" else "secondary", stream=stream)
        key_s = style(str(row.get("key", "")), "primary_bright" if active else "muted", bold=active, stream=stream)
        meta_bits: list[str] = []
        if row.get("explicit"):
            meta_bits.append("explicit")
        if row.get("observations") is not None:
            meta_bits.append(f"{row['observations']}x")
        if not active:
            meta_bits.append("pending")
        meta_s = style(" ".join(meta_bits), "muted", stream=stream)
        lines.append(f"  {scope_badge} {key_s}  {meta_s}".rstrip())
        if row.get("rule"):
            lines.append(f"    {style(row['rule'], 'text_dim' if active else 'muted', stream=stream)}")
    return "\n".join(lines)


def _render_doctor(data: Any, stream: Any) -> str:
    if not isinstance(data, dict):
        return _render_generic("doctor", data, stream)
    g = glyphs(stream)
    ok = bool(data.get("ok"))
    default_want_workflow = bool(data.get("want_workflow", True))
    lines = [
        banner(
            title="doctor",
            subtitle="harness and installation check",
            meta=[("status", "ok" if ok else "needs attention")],
            stream=stream,
        )
    ]
    agents = data.get("agents") or {}
    if isinstance(agents, dict) and agents:
        lines.append(section("harnesses", stream=stream))
        for name, info in agents.items():
            if not isinstance(info, dict):
                lines.append(status_line("info", str(name), str(info), stream=stream))
                continue
            if info.get("configured") is False:
                lines.append(status_line("skip", name, "not configured", stream=stream))
                continue
            cli_ok = bool(info.get("cli"))
            router_ok = bool(info.get("router"))
            native_ok = bool(info.get("native", True))
            want_workflow = bool(info.get("want_workflow", default_want_workflow))
            workflow_ok = native_ok or not want_workflow
            missing = info.get("missing") or []
            mode = info.get("mode")
            mode_ok = info.get("mode_current", True)
            if router_ok and workflow_ok and not missing and mode_ok:
                state = "ok"
                suffix = f" ({mode})" if mode else ""
                if not cli_ok:
                    suffix += f" {g['bullet']} cli not on path"
                detail = f"router + skills ready{suffix}"
            else:
                state = "warn" if cli_ok else "err"
                issues = []
                if not cli_ok:
                    issues.append("cli missing")
                if not router_ok:
                    issues.append("router missing")
                if want_workflow and not native_ok:
                    issues.append("workflows outdated")
                if missing:
                    issues.append(f"missing skills: {', '.join(missing)}")
                if mode and not mode_ok:
                    issues.append(f"mode {mode} outdated")
                elif not mode_ok:
                    issues.append("mode missing")
                detail = "; ".join(issues) or "incomplete"
            lines.append(status_line(state, name, detail, stream=stream))

    storage = data.get("storage")
    if isinstance(storage, dict) and storage:
        lines.append("")
        lines.append(section("storage", stream=stream))
        backend = str(storage.get("backend") or "sqlite")
        reachable = storage.get("reachable")
        target = storage.get("target")
        err_msg = storage.get("error")
        if reachable is False:
            st = "err"
            detail = f"unreachable ({err_msg})" if err_msg else "unreachable"
            if target:
                detail = f"{target} {g['bullet']} {detail}"
        elif reachable is True:
            st = "ok"
            detail = f"{target} {g['bullet']} reachable" if target else "reachable"
        else:
            st = "info"
            detail = str(target or "")
        lines.append(status_line(st, backend, detail, stream=stream))

    repo = data.get("project")
    if isinstance(repo, dict):
        lines.append("")
        lines.append(section("this repository", stream=stream))
        checks = repo.get("checks")
        lines.append(status_line("ok" if checks else "skip", "checks", checks or "none found", stream=stream))
        for issue in repo.get("stale") or []:
            lines.append(status_line("warn", "stale", str(issue), stream=stream))
        skill = repo.get("verify_skill")
        lines.append(status_line("ok" if skill else "skip", "verify skill", skill or "none", stream=stream))

    extras = []
    if "bridge" in data:
        extras.append(("ok" if data["bridge"] else "skip", "share bridge", "present" if data["bridge"] else "not configured"))
    if data.get("sharing") is not None:
        extras.append(("ok" if data["sharing"] else "err", "sharing online", "reachable" if data["sharing"] else "failed"))
    if extras:
        lines.append("")
        lines.append(section("services", stream=stream))
        for st, lbl, det in extras:
            lines.append(status_line(st, lbl, det, stream=stream))
    return "\n".join(lines)


def _render_db(action: str | None, data: Any, stream: Any) -> str:
    if not isinstance(data, dict):
        return _render_generic("db", data, stream)

    if action == "status":
        lines = [section("database", stream=stream)]
        lines.append(kv("backend", data.get("backend", "unknown"), tone="accent", stream=stream))
        if data.get("target"):
            lines.append(kv("target", data["target"], tone="text_dim", stream=stream))
        if "reachable" in data:
            if data["reachable"]:
                lines.append(kv("state", "reachable", tone="success", stream=stream))
            else:
                lines.append(kv("state", f"unreachable ({data.get('error', 'error')})", tone="error", stream=stream))
        if data.get("schema") is not None:
            lines.append(kv("schema", f"v{data['schema']}", tone="text_dim", stream=stream))
        if data.get("spooled") is not None:
            lines.append(kv("spooled", data["spooled"], tone="warning" if data["spooled"] else "text_dim", stream=stream))
        if data.get("rejected") is not None:
            lines.append(kv("rejected", data["rejected"], tone="warning" if data["rejected"] else "text_dim", stream=stream))
        if data.get("cleared"):
            lines.append(kv("cleared", data["cleared"], tone="success", stream=stream))
        if data.get("snapshot"):
            lines.append(kv("snapshot", f"{data['snapshot']} utc", tone="muted", stream=stream))
        rows = data.get("rows")
        if isinstance(rows, dict) and rows:
            lines.append("")
            lines.append(section("tables", stream=stream))
            for table, count in rows.items():
                lines.append(kv(table, count, tone="text", stream=stream))
        if data.get("rejected_lessons"):
            lines.append("")
            lines.append(
                warn(
                    f"{len(data['rejected_lessons'])} queued preference change(s) were rejected.",
                    stream=stream,
                )
            )
        return "\n".join(lines)

    if action == "set":
        lines = [
            section("database", stream=stream),
            status_line("ok", "saved postgres connection", str(data.get("saved", "")), stream=stream),
            kv("backend", data.get("backend", ""), tone="accent", stream=stream),
        ]
        if data.get("note"):
            lines.append(note(str(data["note"]), stream=stream))
        if data.get("next"):
            lines.append(hint(str(data["next"]), stream=stream))
        return "\n".join(lines)

    if action == "use":
        return "\n".join(
            [
                section("database", stream=stream),
                status_line("ok", f"switched backend to {data.get('backend', '')}", stream=stream),
            ]
        )

    if action == "migrate":
        g = glyphs(stream)
        dry = bool(data.get("dry_run"))
        title = "migrate (dry run)" if dry else "migrate"
        lines = [section(title, stream=stream)]
        arrow = g["arrow"]
        detail = "already in sync" if data.get("already_copied") else ""
        lines.append(
            status_line(
                "ok" if data.get("ok", True) else "err",
                f"{data.get('source', '')} {arrow} {data.get('target', '')}",
                detail,
                stream=stream,
            )
        )
        rows = data.get("rows")
        if isinstance(rows, dict):
            for table, count in rows.items():
                lines.append(kv(table, f"{count} rows", tone="text_dim", stream=stream))
        if data.get("sqlite_backup"):
            lines.append(kv("backup", data["sqlite_backup"], tone="muted", stream=stream))
        if data.get("warning"):
            lines.append(warn(str(data["warning"]), stream=stream))
        return "\n".join(lines)

    if action == "grant-reader":
        views = ", ".join(data.get("views") or [])
        return "\n".join(
            [
                section("database", stream=stream),
                status_line("ok", f"granted select to {data.get('role', '')}", views, stream=stream),
            ]
        )

    return _render_generic("db", data, stream)


def _render_verify(data: Any, stream: Any) -> str:
    if not isinstance(data, dict):
        return _render_generic("verify", data, stream)
    if "ok" not in data:
        lines = [section("verify plan", stream=stream)]
        for group, cmds in data.items():
            if isinstance(cmds, list):
                joined = " && ".join(" ".join(str(x) for x in c) for c in cmds if isinstance(c, list))
                lines.append(kv(group, joined or str(cmds), tone="text_dim", stream=stream))
            else:
                lines.append(kv(group, cmds, tone="text_dim", stream=stream))
        return "\n".join(lines)

    lines = [section("verify", stream=stream)]
    if data.get("head"):
        lines.append(kv("head", str(data["head"])[:12], tone="muted", stream=stream))
    checks = data.get("checks") or data.get("completed") or []
    for row in checks:
        if isinstance(row, dict):
            secs = row.get("seconds") or []
            med = row.get("median")
            detail = f"{med}s" if med is not None else ""
            if len(secs) > 1 and row.get("spread") is not None:
                detail += f" ({len(secs)} runs, spread {row['spread']}s)"
            lines.append(status_line("ok", str(row.get("group", "check")), detail, stream=stream))
    if not data.get("ok"):
        lines.append(
            status_line(
                "err",
                str(data.get("group", "check")),
                f"exit {data.get('exit', 1)}",
                stream=stream,
            )
        )
    return "\n".join(lines)


def _render_handoff(data: Any, stream: Any) -> str:
    if not isinstance(data, dict):
        return _render_generic("handoff", data, stream)
    lines = [section("handoff", stream=stream)]
    if data.get("branch"):
        lines.append(kv("branch", data["branch"], tone="secondary", stream=stream))
    if data.get("head"):
        lines.append(kv("head", str(data["head"])[:12], tone="muted", stream=stream))
    if data.get("next"):
        lines.append(kv("next", data["next"], tone="text", stream=stream))
    if data.get("verified"):
        lines.append(kv("verified", data["verified"], tone="success", stream=stream))
    if data.get("blocker"):
        lines.append(kv("blocker", data["blocker"], tone="warning", stream=stream))
    changed = data.get("changed") or []
    if changed:
        lines.append(kv("changed", f"{len(changed)} file(s)", tone="text_dim", stream=stream))
        for item in changed[:10]:
            lines.append(f"    {style(item, 'muted', stream=stream)}")
        if len(changed) > 10:
            lines.append(f"    {style(f'... and {len(changed) - 10} more', 'muted', stream=stream)}")
    return "\n".join(lines)


def _render_review(data: Any, stream: Any) -> str:
    if not isinstance(data, dict):
        return _render_generic("review", data, stream)
    if "scope" in data or "stat" in data:
        ok = bool(data.get("ok", True))
        lines = [
            section("review", stream=stream),
            status_line(
                "ok" if ok else "err",
                "diff & whitespace check",
                str(data.get("head", ""))[:12],
                stream=stream,
            ),
        ]
        changed = data.get("changed") or []
        if changed:
            lines.append(kv("changed", f"{len(changed)} file(s)", tone="text_dim", stream=stream))
        stat = (data.get("stat") or "").strip()
        if stat:
            for sline in stat.splitlines():
                lines.append(f"  {style(sline, 'text_dim', stream=stream)}")
        if data.get("limit"):
            lines.append(hint(str(data["limit"]), stream=stream))
        return "\n".join(lines)
    return _render_generic("review", data, stream)


def _render_evidence(data: Any, stream: Any) -> str:
    if not isinstance(data, dict):
        return _render_generic("evidence", data, stream)
    g = glyphs(stream)
    lines = [section("evidence", stream=stream)]
    if data.get("head"):
        lines.append(kv("head", str(data["head"])[:12], tone="muted", stream=stream))
    for item in data.get("files") or []:
        if not isinstance(item, dict):
            continue
        bits = [_human_size(item.get("size", 0))]
        if item.get("sha256"):
            bits.append(str(item["sha256"])[:12])
        dims = [
            f"{s['width']}x{s['height']}"
            for s in (item.get("streams") or [])
            if isinstance(s, dict) and s.get("width") and s.get("height")
        ]
        if dims:
            bits.append(dims[0])
        dur = (item.get("format") or {}).get("duration") if isinstance(item.get("format"), dict) else None
        if dur:
            try:
                bits.append(f"{float(dur):.1f}s")
            except (TypeError, ValueError):
                pass
        lines.append(status_line("ok", str(item.get("name", "file")), f" {g['bullet']} ".join(bits), stream=stream))
    if data.get("manifest"):
        lines.append(kv("manifest", data["manifest"], tone="muted", stream=stream))
    if data.get("review"):
        lines.append(hint(str(data["review"]), stream=stream))
    return "\n".join(lines)


def _render_share(data: Any, stream: Any) -> str:
    if not isinstance(data, dict):
        return _render_generic("share", data, stream)
    g = glyphs(stream)
    verified = bool(data.get("verified", True))
    vis = data.get("visibility") or "link"
    detail = f"{vis} {g['bullet']} {_human_size(data.get('size', 0))}"
    return "\n".join(
        [
            section("share", stream=stream),
            status_line("ok" if verified else "warn", str(data.get("url", "")), detail, stream=stream),
        ]
    )


def _render_bind(data: Any, stream: Any) -> str:
    if isinstance(data, dict) and "profile" in data:
        return "\n".join(
            [
                section("bind", stream=stream),
                status_line("ok", f"project profile set to {data['profile']}", stream=stream),
            ]
        )
    return _render_generic("bind", data, stream)


def _render_config(action: str | None, data: Any, stream: Any) -> str:
    if not isinstance(data, dict):
        return _render_generic("config", data, stream)
    if "preferences" in data or "harnesses" in data or "defaults" in data:
        lines = [section("config", stream=stream)]
        if "configured" in data:
            lines.append(
                kv(
                    "configured",
                    "yes" if data["configured"] else "no",
                    tone="success" if data["configured"] else "warning",
                    stream=stream,
                )
            )
        harnesses = data.get("harnesses")
        if harnesses is not None:
            lines.append(
                kv("harnesses", ", ".join(harnesses) if harnesses else "none", tone="accent", stream=stream)
            )
        if data.get("mode"):
            lines.append(kv("mode", data["mode"], tone="secondary", stream=stream))
        if data.get("theme"):
            lines.append(kv("theme", data["theme"], tone="primary_bright", stream=stream))
        if "t3_activity" in data:
            lines.append(kv("t3 activity", "on" if data["t3_activity"] else "off", tone="text_dim", stream=stream))
        updates_cfg = data.get("updates")
        if isinstance(updates_cfg, dict) and updates_cfg.get("mode"):
            lines.append(kv("updates", updates_cfg["mode"], tone="accent", stream=stream))

        prefs = data.get("preferences")
        if isinstance(prefs, dict):
            lines.append("")
            lines.append(section("preferences", stream=stream))
            for k, v in prefs.items():
                lines.append(kv(k.replace("_", " "), v, tone="text", stream=stream))

        defaults = data.get("defaults")
        if isinstance(defaults, dict) and defaults:
            enabled = [k for k, v in defaults.items() if v]
            disabled = [k for k, v in defaults.items() if not v]
            lines.append("")
            lines.append(section(f"defaults ({len(enabled)}/{len(defaults)} on)", stream=stream))
            if disabled:
                lines.append(kv("disabled", ", ".join(disabled), tone="warning", stream=stream))
            else:
                lines.append(status_line("ok", "all opinionated defaults enabled", stream=stream))

        packs = data.get("packs")
        if isinstance(packs, dict) and packs:
            on_packs = [k.replace("_", " ") for k, v in packs.items() if v]
            lines.append("")
            lines.append(section("packs", stream=stream))
            lines.append(kv("enabled", ", ".join(on_packs) if on_packs else "none", tone="text_dim", stream=stream))
        return "\n".join(lines)

    if action == "reset":
        return "\n".join([section("config", stream=stream), status_line("ok", "config reset to defaults", stream=stream)])
    return _render_generic(f"config {action}" if action else "config", data, stream)


def _render_setup(data: Any, stream: Any) -> str:
    if not isinstance(data, dict):
        return _render_generic("setup", data, stream)
    ok = bool(data.get("ok", True))
    dry = bool(data.get("dry_run"))
    sub = "dry run preview" if dry else ("setup complete" if ok else "setup finished with issues")
    lines = [banner("tinderbox", subtitle=sub, stream=stream)]

    harnesses = data.get("harnesses")
    if harnesses is not None:
        lines.append(
            kv("harnesses", ", ".join(harnesses) if harnesses else "none", tone="accent", stream=stream)
        )
    prefs = data.get("preferences")
    if isinstance(prefs, dict):
        summary = ", ".join(f"{k.replace('_', ' ')}: {v}" for k, v in prefs.items())
        lines.append(kv("preferences", summary, tone="text", stream=stream))

    steps = data.get("steps") or data.get("installed")
    if isinstance(steps, list) and steps:
        lines.append("")
        lines.append(section("installed", stream=stream))
        for item in steps:
            if isinstance(item, dict):
                st = item.get("state") or ("ok" if item.get("ok", True) else "err")
                lines.append(status_line(st, str(item.get("label") or item.get("name") or ""), str(item.get("detail") or ""), stream=stream))
            else:
                lines.append(status_line("ok", str(item), stream=stream))
    elif isinstance(steps, dict) and steps:
        lines.append("")
        lines.append(section("installed", stream=stream))
        for k, v in steps.items():
            lines.append(status_line("ok" if v else "skip", str(k), "" if isinstance(v, bool) else str(v), stream=stream))

    for w in data.get("warnings") or []:
        lines.append(warn(str(w), stream=stream))
    if data.get("backup"):
        lines.append(kv("backup", data["backup"], tone="muted", stream=stream))
    if data.get("next"):
        lines.append("")
        lines.append(hint(str(data["next"]), stream=stream))
    return "\n".join(lines)


def _render_decision(data: Any, stream: Any) -> str:
    g = glyphs(stream)
    rows = data if isinstance(data, list) else [data]
    if not rows:
        return "\n".join([section("decisions", stream=stream), note("no decisions recorded in this thread.", stream=stream)])
    lines = [section(f"decisions ({len(rows)})" if len(rows) > 1 else "decision", stream=stream)]
    for row in rows:
        if not isinstance(row, dict):
            lines.append(f"  {row}")
            continue
        before, after = row.get("from"), row.get("to")
        if before and after:
            change = f"{before} {g['arrow']} {after}"
        else:
            change = str(after or before or "")
        st = "info" if row.get("status") == "off" else "ok"
        label = f"{row.get('source', '')} {row.get('action', '')} {row.get('target', '')}".strip()
        lines.append(status_line(st, label, change, stream=stream))
        if row.get("note"):
            lines.append("    " + hint(str(row["note"]), stream=stream))
        if row.get("status") == "off":
            lines.append("    " + hint("telemetry is off here; nothing stored", stream=stream))
    return "\n".join(lines)


def _render_telemetry(action: str | None, data: Any, stream: Any) -> str:
    if action == "decisions":
        return _render_decision(data, stream)
    if action == "import" and isinstance(data, dict):
        st = data.get("status", "ok")
        state = "ok" if st == "stored" else ("skip" if st == "off" else "warn")
        detail = f"{data.get('imported', 0)} row(s)"
        if data.get("error"):
            detail += f" ({data['error']})"
        return "\n".join(
            [
                section("telemetry import", stream=stream),
                status_line(state, f"status: {st}", detail, stream=stream),
            ]
        )
    if action == "erase" and isinstance(data, dict):
        erased = data.get("erased") or {}
        detail = ", ".join(f"{k}: {v}" for k, v in erased.items()) if isinstance(erased, dict) else str(erased)
        return "\n".join(
            [
                section("telemetry erase", stream=stream),
                status_line("ok" if data.get("ok", True) else "err", "erased rows", detail, stream=stream),
            ]
        )
    if action == "export" and isinstance(data, list):
        if not data:
            return "\n".join([section("telemetry export", stream=stream), note("no rows matched.", stream=stream)])
        lines = [section(f"telemetry export ({len(data)} rows)", stream=stream)]
        for row in data[:20]:
            if isinstance(row, dict):
                view = badge(str(row.get("view", "row")), "primary_dim", stream=stream)
                key = style(str(row.get("key") or row.get("source") or ""), "primary_bright", stream=stream)
                ev = style(str(row.get("event") or row.get("action") or ""), "text_dim", stream=stream)
                lines.append(f"  {view} {key} {ev}".rstrip())
        if len(data) > 20:
            lines.append("  " + hint(f"showing 20 of {len(data)} rows; use --json for full export", stream=stream))
        return "\n".join(lines)
    return _render_generic(f"telemetry {action}" if action else "telemetry", data, stream)


def _render_generic(title: str | None, data: Any, stream: Any) -> str:
    if data is None:
        return ""
    if isinstance(data, str):
        return data
    lines: list[str] = []
    if title:
        lines.append(section(title, stream=stream))
    if isinstance(data, dict):
        if not data:
            lines.append(note("empty.", stream=stream))
            return "\n".join(lines)
        for k, v in data.items():
            if isinstance(v, dict):
                lines.append(kv(str(k), "", tone="text", stream=stream))
                for sk, sv in v.items():
                    lines.append("  " + kv(str(sk), sv, key_width=12, tone="text_dim", stream=stream))
            elif isinstance(v, list):
                if not v:
                    lines.append(kv(str(k), "none", tone="muted", stream=stream))
                elif all(not isinstance(x, (dict, list)) for x in v):
                    lines.append(kv(str(k), ", ".join(str(x) for x in v), tone="text_dim", stream=stream))
                else:
                    lines.append(kv(str(k), f"{len(v)} item(s)", tone="text_dim", stream=stream))
            else:
                tone = "success" if k == "ok" and v is True else ("error" if k == "ok" and v is False else "text")
                lines.append(kv(str(k), v, tone=tone, stream=stream))
        return "\n".join(lines)
    if isinstance(data, list):
        if not data:
            lines.append(note("nothing to show.", stream=stream))
            return "\n".join(lines)
        g = glyphs(stream)
        for item in data:
            if isinstance(item, dict):
                summary = "  ".join(f"{k}={v}" for k, v in item.items() if v is not None)
                lines.append(f"  {style(g['bullet'], 'primary_dim', stream=stream)} {style(summary, 'text_dim', stream=stream)}")
            else:
                lines.append(f"  {style(g['bullet'], 'primary_dim', stream=stream)} {style(str(item), 'text', stream=stream)}")
        return "\n".join(lines)
    lines.append(f"  {data}")
    return "\n".join(lines)


def _render_update(data: Any, stream: Any) -> str:
    if not isinstance(data, dict):
        return _render_generic("update", data, stream)
    g = glyphs(stream)
    action = data.get("action")
    cur = data.get("current") or ""
    latest = data.get("latest") or ""
    cur_tag = f"v{cur}" if cur and not str(cur).startswith("v") else str(cur)
    lat_tag = f"v{latest}" if latest and not str(latest).startswith("v") else str(latest)
    lines = [section("update", stream=stream)]
    if action == "check":
        if data.get("error"):
            lines.append(status_line("warn", "could not reach github releases", str(data["error"]), stream=stream))
        elif data.get("update_available"):
            lines.append(status_line("info", f"update available: {cur_tag} {g['arrow']} {lat_tag}", "run `tb update` to install", stream=stream))
        else:
            lines.append(status_line("ok", f"up to date ({cur_tag or 'unknown'})", "", stream=stream))
        install = data.get("install")
        if isinstance(install, dict) and install.get("kind"):
            detail = install.get("reason") or install.get("root") or ""
            lines.append(kv("install", f"{install['kind']} ({detail})" if detail else install["kind"], tone="text_dim", stream=stream))
    elif action == "updated":
        detail = "synced skills and router" if data.get("synced_setup") else ""
        lines.append(status_line("ok", f"updated tinderbox {cur_tag} {g['arrow']} {lat_tag}", detail, stream=stream))
    elif action in ("dry-run", "dry_run"):
        detail = str(data.get("detail") or "")
        cmds = data.get("commands")
        if not detail and isinstance(cmds, list) and cmds:
            detail = f"{len(cmds)} step(s)"
        lines.append(status_line("info", f"would update {cur_tag} {g['arrow']} {lat_tag}", detail, stream=stream))
        if isinstance(cmds, list):
            for c in cmds:
                lines.append(hint(str(c), stream=stream))
    elif action == "skipped":
        lines.append(status_line("warn", f"skipped update ({cur_tag} {g['arrow']} {lat_tag})", str(data.get("reason") or ""), stream=stream))
    elif action == "noop":
        lines.append(status_line("ok", str(data.get("message") or f"already up to date ({cur_tag})"), "", stream=stream))
    else:
        return _render_generic("update", data, stream)
    if data.get("hint"):
        lines.append(hint(str(data["hint"]), stream=stream))
    if data.get("url"):
        lines.append(kv("release", data["url"], tone="muted", stream=stream))
    return "\n".join(lines)


def render_result(cmd: str | None, action: str | None, data: Any, stream: Any = None) -> str:
    """Format a tinderbox command payload in clean lowercase fl1nt style."""
    target = _stream_or_stdout(stream)
    if cmd == "learn":
        return _render_learn(action, data, target)
    if cmd == "doctor":
        return _render_doctor(data, target)
    if cmd == "db":
        return _render_db(action, data, target)
    if cmd == "verify":
        return _render_verify(data, target)
    if cmd == "handoff":
        return _render_handoff(data, target)
    if cmd == "review":
        return _render_review(data, target)
    if cmd == "evidence":
        return _render_evidence(data, target)
    if cmd == "share":
        return _render_share(data, target)
    if cmd == "bind":
        return _render_bind(data, target)
    if cmd == "config":
        return _render_config(action, data, target)
    if cmd == "setup":
        return _render_setup(data, target)
    if cmd == "update":
        return _render_update(data, target)
    if cmd == "decision":
        return _render_decision(data, target)
    if cmd == "telemetry":
        return _render_telemetry(action, data, target)
    title = f"{cmd} {action}".strip() if cmd else None
    return _render_generic(title, data, target)


# ---------------------------------------------------------------------------
# Argparse formatter
# ---------------------------------------------------------------------------


_SECTION_LINE_RE = re.compile(r"^([a-z][a-z0-9 _/-]*):$")
_OPTION_LINE_RE = re.compile(r"^(\s+)(-[^\s,]+(?:,\s*--[^\s]+)?(?:\s+[A-Z0-9_{},|-]+)?)(\s{2,})(.*)$")


class FlintHelpFormatter(argparse.RawDescriptionHelpFormatter):
    """Argparse formatter using lowercase fl1nt violet/cyan styling on color TTYs."""

    def start_section(self, heading: str | None) -> None:
        if heading:
            heading = heading.lower()
        super().start_section(heading)

    def format_help(self) -> str:
        # Strip any built-in argparse ANSI codes (Python 3.14+) before applying fl1nt theme.
        raw = strip_ansi(super().format_help())
        colored = color_mode(sys.stdout) != "none"
        out: list[str] = []
        for line in raw.splitlines():
            if line.lower().startswith("usage:"):
                rest = line[len("usage:"):].lstrip()
                if colored:
                    out.append(
                        f"{style('//', 'primary_dim')} {style('usage', 'primary', bold=True)}  "
                        f"{style(rest, 'text')}"
                    )
                else:
                    out.append(f"usage: {rest}")
                continue
            sec_match = _SECTION_LINE_RE.match(line)
            if sec_match:
                title = sec_match.group(1)
                if colored:
                    out.append(section(title))
                else:
                    out.append(f"// {title}")
                continue
            if colored:
                opt_match = _OPTION_LINE_RE.match(line)
                if opt_match:
                    indent, flag_part, gap, help_part = opt_match.groups()
                    out.append(
                        f"{indent}{style(flag_part, 'accent')}{gap}{style(help_part, 'text_dim')}"
                    )
                    continue
            out.append(line)
        return "\n".join(out) + ("\n" if raw.endswith("\n") else "")
