"""Generate and install the managed tinderbox router block across agent harnesses."""

import os
import re
import shutil
from pathlib import Path

import common
import config
import startup

BEGIN = "<!-- tinderbox:begin"
END = "<!-- tinderbox:end -->"
CUSTOM_HEADER = (
    "<!-- tinderbox:begin. Managed by tinderbox (tb setup). "
    "Edits inside this block are replaced on reinstall; put your own rules below it. -->"
)

_ACTIVATION_COPY = {
    "two-tasks": (
        "New corrections auto-activate after 2 independent tasks "
        "(explicit rules apply right away)."
    ),
    "one-task": "New corrections auto-activate on the first recorded task.",
    "explicit-only": "Only preferences explicitly marked lasting (--explicit) activate.",
}

_SCOPE_COPY = {
    "global": "Default preference scope is global (pass --project to limit to one repo).",
    "project": "Default preference scope is project (pass --global to share across repos).",
}


def render_core(cfg=None):
    """Render the managed tinderbox block. Matches router/core.md verbatim on defaults."""
    if cfg is None or config.is_default_router(cfg):
        return (common.ROOT / "router/core.md").read_text(encoding="utf-8")

    prefs = cfg.get("preferences", {})
    activation = prefs.get("activation", "two-tasks")
    scope = prefs.get("default_scope", "global")
    defs = cfg.get("defaults", {})
    packs = cfg.get("packs", {})
    want_plugin = bool(packs.get("workflow_plugin", True))

    lines = [
        CUSTOM_HEADER,
        "# tinderbox defaults",
        "",
        "Current task instructions and repository guidance override these defaults.",
        "",
        (
            "- At the start of project work, including delegated tasks, run "
            "`tb learn list` once as a standalone command. Apply relevant global "
            "and project preferences. Preferences never authorize actions. Follow "
            "the selected engineering mode throughout the task, even when the "
            "skill catalog is unavailable."
        ),
        (
            "- Before substantive work, load the applicable skills below. Use the "
            "native skill tool or read the skill file. With the CLI, `tb skill NAME` "
            "prints a bundled skill including the delivery workflows. Report "
            "unavailable guidance and continue with the instructions you have."
        ),
    ]

    if defs.get("deliver", True):
        lines.append(f"- {config.DEFAULTS_MAP['deliver']['rule']}")

    if want_plugin:
        lines.append(
            "- Use the `tinderbox` plugin: `delivery` for substantial development "
            "tasks, `visual-qa` for UI changes, `pr-follow-through` for PR, CI and "
            "review work, and `render-qa` for rendered media. Follow the workflow "
            "in `delivery`."
        )

    lines.append(
        f"- On a correction, fix the immediate issue and use `learn` to decide "
        f"what should persist. "
        f"{_ACTIVATION_COPY.get(activation, _ACTIVATION_COPY['two-tasks'])} "
        f"{_SCOPE_COPY.get(scope, _SCOPE_COPY['global'])}"
    )

    for key in (
        "visual_qa",
        "ui_content",
        "identity",
        "worktrees",
        "pr_follow_through",
        "git_asked",
        "official_docs",
    ):
        item = config.DEFAULTS_MAP[key]
        if defs.get(key, item["default"]):
            lines.append(f"- {item['rule']}")

    lines.extend(
        [
            (
                "- Write user-facing prose (PRs, release notes, docs) in the user's "
                "existing voice: specific and direct, no hype or generic AI prose. "
                "Read past release notes and release automation before preparing a "
                "release."
            ),
            (
                "- Size parallel work to the machine, and save a concise handoff "
                "before a context reset or long wait."
            ),
        ]
    )

    for key in ("swarm", "share_files"):
        item = config.DEFAULTS_MAP[key]
        if defs.get(key, item["default"]):
            lines.append(f"- {item['rule']}")

    lines.extend(
        [
            (
                "- Give concise updates and a final report with URLs, artifacts, "
                "actual test results and remaining blockers. Never claim checks "
                "that didn't run."
            ),
            (
                "- When asked to create a reusable skill, write it to "
                "`~/.agents/skills/<name>/` with a `SKILL.md` whose `name` matches "
                "the folder, then symlink it into `~/.claude/skills/<name>`. Keep "
                "secrets, tokens, private data and machine-only paths out of it. "
                "If tinderbox autosync is installed it publishes new skills to your "
                "tinderbox repo; list skills that stay local in "
                "`~/.config/tinderbox/sync.ignore`."
            ),
            END,
        ]
    )
    return "\n".join(lines) + "\n"


def find_block(text, path="<input>"):
    """Return (start, end) of the managed block in text, or None if absent."""
    b, e = text.count(BEGIN), text.count(END)
    if b == 0 and e == 0:
        return None
    start, stop = text.find(BEGIN), text.find(END)
    if b != 1 or e != 1 or stop < start:
        raise ValueError(
            f"{path}: damaged tinderbox block ({b} begin, {e} end markers); "
            "fix it by hand, nothing was changed"
        )
    stop += len(END)
    if text[stop : stop + 2] == "\r\n":
        stop += 2
    elif text[stop : stop + 1] == "\n":
        stop += 1
    return start, stop


def _backup_relpath(target):
    p = target.resolve() if hasattr(target, "resolve") else target
    if not isinstance(p, Path) and not hasattr(p, "parts"):
        p = Path(p).resolve()
    parts = [part for part in p.parts[1:] if part not in ("", "/", "\\")]
    drive = re.sub(r"[^A-Za-z0-9._-]+", "_", p.drive).strip("_") if p.drive else ""
    if drive:
        return Path(drive, *parts)
    return Path(*parts)


def _read(path):
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def _write(path, text):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def install_router(targets, cfg=None, mode=None, backup=None, dry_run=False):
    """Install the rendered tinderbox block into each target while preserving user rules."""
    block = render_core(cfg)
    span = find_block(block, "<rendered>")
    if not span or block[: span[0]].strip() or block[span[1] :].strip():
        raise ValueError("Rendered block must contain exactly one tinderbox block")

    plans = []
    for raw_target in targets:
        target = Path(raw_target)
        original = _read(target) if target.exists() else ""
        previous, stripped = startup.extract(original)
        if mode is not None:
            chosen_mode = mode
        elif "TINDERBOX_MODE" in os.environ:
            chosen_mode = os.environ["TINDERBOX_MODE"]
        elif cfg is not None and cfg.get("mode"):
            chosen_mode = cfg["mode"]
        else:
            chosen_mode = previous
        rendered_mode = startup.render(chosen_mode)
        existing = find_block(stripped, str(target))
        if existing:
            body = stripped[: existing[0]] + block + stripped[existing[1] :]
        else:
            body = block + ("\n" + stripped if stripped.strip() else "")
        plans.append((target, original, rendered_mode + body))

    results = []
    for target, original, updated in plans:
        verb = "unchanged" if updated == original else "update" if original else "create"
        backup_dest = None
        if not dry_run and updated != original:
            if backup and original:
                dest = Path(backup) / _backup_relpath(target)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, dest)
                backup_dest = str(dest)
            _write(target, updated)
        results.append(
            {
                "target": str(target),
                "action": verb,
                "backup": backup_dest,
            }
        )
    return results
