"""Render an explicitly selected engineering mode without publishing it on sync."""
from pathlib import Path
import re

from common import ROOT
BEGIN = "<!-- tinderbox-mode:"
END = "<!-- /tinderbox-mode -->"


def bundled(name):
    if re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", name):
        for base in (ROOT / "skills", ROOT / "plugins/tinderbox/skills"):
            path = base / name / "SKILL.md"
            if path.is_file() and path.resolve().is_relative_to(base.resolve()):
                return path
    raise ValueError("Unknown bundled skill")


def render(name):
    if not name:
        return ""
    if not name.endswith("-mode"):
        raise ValueError("Select a bundled -mode skill")
    body = bundled(name).read_text().split("\n---\n", 1)[-1].strip()
    if not body or "<!--" in body:
        raise ValueError("Invalid mode body")
    return (f"{BEGIN}{name} -->\n"
            f"`{name}` in full, so don't load the skill. It applies to every engineering task, "
            "delegated or not. The task and repository instructions take priority.\n\n"
            f"{body}\n{END}\n")


def extract(text):
    if BEGIN not in text and END not in text:
        return "", text
    match = re.search(
        re.escape(BEGIN) + r"([a-z0-9-]+) -->\r?\n.*?" + re.escape(END) + r"(?:\r?\n)?",
        text,
        re.S,
    )
    if not match or text.count(BEGIN) != 1 or text.count(END) != 1:
        raise ValueError("Damaged tinderbox mode block")
    return match[1], text[:match.start()] + text[match.end():]
