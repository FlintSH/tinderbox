"""Guided setup wizard, cross-platform installer, and `tb config` commands."""

from __future__ import annotations

import argparse
import filecmp
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import common
import config
import router_gen
import shellpath
import startup
import store
import theme


def register(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--defaults",
        action="store_true",
        help="skip prompts and apply defaults (using detected agents, or --harnesses)",
    )
    parser.add_argument(
        "-y",
        "--yes",
        action="store_true",
        help="skip the final confirmation prompt",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="preview every action without writing files or cloning upstream",
    )
    parser.add_argument(
        "--harnesses",
        metavar="LIST",
        help="comma-separated agents (claude,codex,opencode,antigravity), auto, or none",
    )
    parser.add_argument(
        "--preferences",
        choices=list(config.PREFERENCE_MODES.keys()),
        help="when learned preferences activate",
    )
    parser.add_argument(
        "--scope",
        choices=["global", "project"],
        help="default preference scope",
    )
    parser.add_argument(
        "--storage",
        choices=["sqlite", "postgres"],
        help="preference and telemetry storage backend",
    )
    parser.add_argument(
        "--mode",
        default=None,
        help="bundled engineering mode (a *-mode skill) or empty string for none",
    )
    default_ids = ", ".join(item["id"] for item in config.DEFAULTS_CATALOG)
    parser.add_argument(
        "--skip-defaults",
        metavar="LIST",
        help=f"comma-separated workflow default ids to turn off ({default_ids})",
    )
    parser.add_argument(
        "--no-skills",
        action="store_true",
        help="skip installing core skills",
    )
    parser.add_argument(
        "--no-plugin",
        action="store_true",
        help="skip installing workflow skills and plugin",
    )
    parser.add_argument(
        "--no-upstream",
        action="store_true",
        help="skip cloning pinned third-party skills",
    )
    t3_group = parser.add_mutually_exclusive_group()
    t3_group.add_argument(
        "--t3",
        dest="t3",
        action="store_true",
        default=None,
        help="enable optional t3 thread activity tracking",
    )
    t3_group.add_argument(
        "--no-t3",
        dest="t3",
        action="store_false",
        default=None,
        help="disable optional t3 thread activity tracking",
    )
    parser.add_argument(
        "--updates",
        choices=list(config.UPDATE_MODES.keys()),
        help="how to handle new releases (notify, auto, or off)",
    )


def register_config(parser: argparse.ArgumentParser) -> None:
    cmds = parser.add_subparsers(dest="action", required=True)
    cmds.add_parser("show", help="show current tinderbox settings")
    cmds.add_parser("path", help="show where config.json lives")
    cmds.add_parser("reset", help="reset config.json back to defaults")


def config_cmd(args: argparse.Namespace) -> dict[str, Any]:
    if args.action == "show":
        return config.load()
    if args.action == "path":
        return {"path": str(config.config_path())}
    if args.action == "reset":
        config.reset()
        return {"ok": True, "reset": True, "config": config.default_config()}
    raise ValueError(f"unknown config action: {args.action}")


def run(args: argparse.Namespace) -> dict[str, Any]:
    return wizard(args=args)


def _available_modes(root: Path | None = None) -> list[str]:
    skills_dir = (root or common.ROOT) / "skills"
    if not skills_dir.is_dir():
        return []
    return sorted(
        d.name
        for d in skills_dir.iterdir()
        if d.is_dir() and d.name.endswith("-mode") and (d / "SKILL.md").is_file()
    )


def _parse_harnesses(raw: str, detected: dict[str, dict[str, Any]]) -> list[str]:
    text = raw.strip().lower()
    if not text or text == "none":
        return []
    if text == "auto":
        return [
            spec["id"]
            for spec in config.HARNESSES
            if detected.get(spec["id"], {}).get("detected")
        ]
    picked: list[str] = []
    for part in text.split(","):
        name = part.strip()
        if not name:
            continue
        if name not in config.HARNESS_MAP:
            valid = ", ".join(config.HARNESS_MAP.keys())
            raise ValueError(f"unknown harness '{name}' (expected one of: {valid}, auto, none)")
        if name not in picked:
            picked.append(name)
    return picked


def _detect_existing_storage(backend_file: Path) -> str:
    if os.environ.get("TINDERBOX_DATABASE_URL", "").strip():
        return "postgres"
    try:
        if backend_file.read_text(encoding="utf-8").strip() == "postgres":
            return "postgres"
    except OSError:
        pass
    return "sqlite"


def _detect_existing_mode(base_home: Path) -> str:
    if "TINDERBOX_MODE" in os.environ:
        return os.environ["TINDERBOX_MODE"].strip()
    for spec in config.HARNESSES:
        rules = base_home / spec["config_dir"] / spec["rules_file"]
        if not rules.is_file():
            continue
        try:
            mode, _ = startup.extract(rules.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if mode:
            return mode
    return ""


def _local_sqlite_rows(base_home: Path) -> int:
    sqlite_path = base_home / ".local/state/tinderbox/lessons.db"
    if not sqlite_path.is_file():
        return 0
    db = store.open_sqlite(sqlite_path)
    try:
        store.ensure_schema(db)
        return sum(db.one(f"SELECT count(*) AS n FROM {t}")["n"] for t in store.TABLES)
    finally:
        db.close()


def _parse_skip_defaults(raw: str) -> list[str]:
    ids: list[str] = []
    for part in raw.split(","):
        name = part.strip()
        if not name:
            continue
        if name not in config.DEFAULTS_MAP:
            valid = ", ".join(config.DEFAULTS_MAP.keys())
            raise ValueError(f"unknown default '{name}' (expected one of: {valid})")
        if name not in ids:
            ids.append(name)
    return ids


def _default_args() -> argparse.Namespace:
    return argparse.Namespace(
        defaults=False,
        yes=False,
        dry_run=False,
        harnesses=None,
        preferences=None,
        scope=None,
        storage=None,
        mode=None,
        skip_defaults=None,
        no_skills=False,
        no_plugin=False,
        no_upstream=False,
        t3=None,
        updates=None,
        json=False,
        pretty=False,
    )


def _emit(out_stream: Any, text: str) -> None:
    target = sys.stdout if out_stream is None else out_stream
    target.write(text + "\n")
    if hasattr(target, "flush"):
        target.flush()


def wizard(
    args: argparse.Namespace | None = None,
    in_stream: Any = None,
    out_stream: Any = None,
    home: Path | str | None = None,
) -> dict[str, Any]:
    """Run interactive or non-interactive tinderbox setup and apply the plan."""
    opts = args if args is not None else _default_args()
    base_home = Path(home) if home is not None else Path.home()
    cfg_file = base_home / ".config/tinderbox/config.json"
    marker = base_home / ".config/tinderbox/thread-activity.enabled"
    url_file = base_home / ".config/tinderbox/database.url"
    backend_file = base_home / ".config/tinderbox/database.backend"

    if getattr(opts, "mode", None) is not None and opts.mode.strip():
        startup.render(opts.mode.strip())

    existing = config.load(cfg_file)
    detected = config.detect_harnesses(home=base_home)
    if existing.get("configured"):
        cfg = config.load(cfg_file)
        if os.environ.get("TINDERBOX_DATABASE_URL", "").strip() or backend_file.is_file():
            cfg["preferences"]["storage"] = _detect_existing_storage(backend_file)
        if not cfg.get("mode"):
            ext_mode = _detect_existing_mode(base_home)
            if ext_mode:
                cfg["mode"] = ext_mode
    else:
        cfg = config.default_config()
        cfg["preferences"]["storage"] = _detect_existing_storage(backend_file)
        cfg["mode"] = _detect_existing_mode(base_home)

    dry_run = bool(getattr(opts, "dry_run", False))
    force_json = bool(getattr(opts, "json", False))
    force_pretty = bool(getattr(opts, "pretty", False))
    interactive = theme.is_interactive_pretty(
        force_json=force_json,
        force_pretty=force_pretty,
        in_stream=in_stream,
        out_stream=out_stream,
    )
    use_defaults = bool(getattr(opts, "defaults", False)) or force_json or not interactive

    if use_defaults:
        if getattr(opts, "harnesses", None) is not None:
            cfg["harnesses"] = _parse_harnesses(opts.harnesses, detected)
        elif existing.get("configured"):
            cfg["harnesses"] = list(existing.get("harnesses") or [])
        else:
            cfg["harnesses"] = [
                spec["id"]
                for spec in config.HARNESSES
                if detected.get(spec["id"], {}).get("detected")
            ]
        if getattr(opts, "preferences", None):
            cfg["preferences"]["activation"] = opts.preferences
        if getattr(opts, "scope", None):
            cfg["preferences"]["default_scope"] = opts.scope
        explicit_storage = bool(getattr(opts, "storage", None))
        if explicit_storage:
            cfg["preferences"]["storage"] = opts.storage
        if getattr(opts, "mode", None) is not None:
            cfg["mode"] = opts.mode.strip()
        if getattr(opts, "skip_defaults", None):
            for key in _parse_skip_defaults(opts.skip_defaults):
                cfg["defaults"][key] = False
        if getattr(opts, "no_skills", False):
            cfg["packs"]["core_skills"] = False
        if getattr(opts, "no_plugin", False):
            cfg["packs"]["workflow_plugin"] = False
        if getattr(opts, "no_upstream", False):
            cfg["packs"]["upstream_skills"] = False
        if getattr(opts, "t3", None) is not None:
            cfg["t3_activity"] = bool(opts.t3)
        elif not existing.get("configured"):
            cfg["t3_activity"] = marker.is_file()
        if getattr(opts, "updates", None):
            cfg["updates"]["mode"] = opts.updates
        return apply_setup(
            cfg,
            dry_run=dry_run,
            home=base_home,
            explicit_storage=explicit_storage,
        )

    # Interactive guided walkthrough
    out = sys.stdout if out_stream is None else out_stream
    say = lambda line="": _emit(out, line)

    say(
        theme.banner(
            "tinderbox",
            subtitle="shared context layer for your agents",
            meta=[("os", common.platform_name()), ("mode", "dry run" if dry_run else "setup")],
            stream=out,
        )
    )
    say()
    say(
        theme.note(
            "hey, welcome to tinderbox. this sets up a shared context layer across whatever agents you use.",
            stream=out,
        )
    )
    say(
        theme.hint(
            "hit enter on anything to keep my defaults, or tweak it to make it yours.",
            stream=out,
        )
    )
    say()

    # 1. Harnesses
    if getattr(opts, "harnesses", None) is not None:
        cfg["harnesses"] = _parse_harnesses(opts.harnesses, detected)
        say(theme.section("agents", stream=out))
        say(
            theme.kv(
                "selected",
                ", ".join(cfg["harnesses"]) if cfg["harnesses"] else "none (cli + preferences only)",
                tone="accent",
                stream=out,
            )
        )
    else:
        harness_options = []
        for spec in config.HARNESSES:
            info = detected[spec["id"]]
            if info["cli"] and info["dir_exists"]:
                detail = "detected cli and config"
            elif info["cli"]:
                detail = "detected cli on path"
            elif info["dir_exists"]:
                detail = "detected config folder"
            else:
                detail = "not detected yet (you can still wire it up)"
            harness_options.append((spec["id"], spec["label"], detail))

        if existing.get("configured"):
            preselected = list(existing.get("harnesses") or [])
        else:
            preselected = [
                spec["id"]
                for spec in config.HARNESSES
                if detected.get(spec["id"], {}).get("detected")
            ]

        cfg["harnesses"] = theme.ask_multi(
            "which agents do you want me to wire up?",
            harness_options,
            selected=preselected,
            hint="pick any mix, or type 'none' if you just want the tb cli and preferences.",
            in_stream=in_stream,
            out_stream=out,
        )
    say()

    # 2. Preferences
    say(
        theme.note(
            "preferences are rules your agents remember across sessions and tools. here's how i run them by default:",
            stream=out,
        )
    )
    say()

    if getattr(opts, "preferences", None):
        cfg["preferences"]["activation"] = opts.preferences
    else:
        pref_opts = [
            (key, spec["label"], spec["detail"])
            for key, spec in config.PREFERENCE_MODES.items()
        ]
        cfg["preferences"]["activation"] = theme.ask_choice(
            "when should a new correction become an active rule?",
            pref_opts,
            default=cfg["preferences"]["activation"],
            in_stream=in_stream,
            out_stream=out,
        )
    say()

    if getattr(opts, "scope", None):
        cfg["preferences"]["default_scope"] = opts.scope
    else:
        scope_opts = [
            ("global", "global across repos", "shared everywhere unless you pass --project"),
            ("project", "per repo by default", "scoped to the current repo unless you pass --global"),
        ]
        cfg["preferences"]["default_scope"] = theme.ask_choice(
            "where should new preferences apply by default?",
            scope_opts,
            default=cfg["preferences"]["default_scope"],
            in_stream=in_stream,
            out_stream=out,
        )
    say()

    if getattr(opts, "storage", None):
        cfg["preferences"]["storage"] = opts.storage
    else:
        storage_opts = [
            ("sqlite", "local sqlite", "stays on this machine, nothing extra to run"),
            ("postgres", "postgres", "sync preferences and telemetry across machines"),
        ]
        cfg["preferences"]["storage"] = theme.ask_choice(
            "where do you want preferences stored?",
            storage_opts,
            default=cfg["preferences"]["storage"],
            in_stream=in_stream,
            out_stream=out,
        )

    pending_pg_url: str | None = None
    if (
        cfg["preferences"]["storage"] == "postgres"
        and not url_file.is_file()
        and not os.environ.get("TINDERBOX_DATABASE_URL", "").strip()
    ):
        say()
        if not dry_run and theme.ask_confirm(
            "want to save a postgres connection string now?",
            default=False,
            hint="saved privately with 0600 permissions after confirmation, or skip and run `tb db set postgres` right after.",
            in_stream=in_stream,
            out_stream=out,
        ):
            entered_url = theme.ask_text(
                "postgres connection string",
                secret=True,
                hint="for example: postgres://user:pass@host/db or service=tinderbox",
                in_stream=in_stream,
                out_stream=out,
            )
            if entered_url:
                if store.valid_url(entered_url):
                    pending_pg_url = entered_url
                    say(
                        theme.status_line(
                            "info",
                            "will save postgres connection on confirm",
                            store.redact(entered_url) or "",
                            stream=out,
                        )
                    )
                else:
                    say(
                        theme.warn(
                            "that didn't look like a postgres url. you can save one later with `tb db set postgres`.",
                            stream=out,
                        )
                    )
        else:
            say(theme.hint("no worries, run `tb db set postgres` whenever you're ready.", stream=out))

    # 3. Workflow defaults (only when at least one harness is selected)
    if cfg["harnesses"]:
        say()
        say(theme.section("workflow defaults", stream=out))
        say(
            theme.note(
                "these are the house rules i put in the managed router block. your own rules outside it stay untouched:",
                stream=out,
            )
        )
        for item in config.DEFAULTS_CATALOG:
            say(theme.hint(f"{item['label']}: {item['detail']}", stream=out))
        say()

        if getattr(opts, "skip_defaults", None):
            for key in _parse_skip_defaults(opts.skip_defaults):
                cfg["defaults"][key] = False
        all_on = all(cfg["defaults"].get(item["id"], True) for item in config.DEFAULTS_CATALOG)
        defaults_pick = theme.ask_choice(
            "want to keep my defaults or pick and choose?",
            [
                ("keep", "keep all my defaults", "installs the full shared block as-is"),
                ("custom", "pick which ones to keep", "toggle individual rules on or off"),
            ],
            default="keep" if all_on else "custom",
            in_stream=in_stream,
            out_stream=out,
        )
        if defaults_pick == "keep":
            cfg["defaults"] = {item["id"]: True for item in config.DEFAULTS_CATALOG}
        else:
            say()
            selected_defs = [
                item["id"]
                for item in config.DEFAULTS_CATALOG
                if cfg["defaults"].get(item["id"], True)
            ]
            chosen_defs = set(
                theme.ask_multi(
                    "pick which defaults to keep",
                    [
                        (item["id"], item["label"], item["detail"])
                        for item in config.DEFAULTS_CATALOG
                    ],
                    selected=selected_defs,
                    hint="toggle any numbers you want to turn off or on, then hit enter.",
                    in_stream=in_stream,
                    out_stream=out,
                )
            )
            cfg["defaults"] = {
                item["id"]: item["id"] in chosen_defs
                for item in config.DEFAULTS_CATALOG
            }

        # 4. Skill packs & extras
        say()
        explicit_pack_flags = any(
            getattr(opts, flag, False) for flag in ("no_skills", "no_plugin", "no_upstream")
        )
        if explicit_pack_flags:
            if getattr(opts, "no_skills", False):
                cfg["packs"]["core_skills"] = False
            if getattr(opts, "no_plugin", False):
                cfg["packs"]["workflow_plugin"] = False
            if getattr(opts, "no_upstream", False):
                cfg["packs"]["upstream_skills"] = False
        else:
            pack_opts = [
                (
                    "core_skills",
                    "core skills",
                    "learn, share-file, ui-content, commit-style, and more",
                ),
                (
                    "workflow_plugin",
                    "workflow skills & plugin",
                    "delivery, visual-qa, pr-follow-through, render-qa",
                ),
                (
                    "upstream_skills",
                    "pinned third-party skills",
                    "vercel react/web guidelines and tstack pr/council skills",
                ),
            ]
            pre_packs = [k for k in config.PACK_KEYS if cfg["packs"].get(k, True)]
            chosen_packs = set(
                theme.ask_multi(
                    "which skill packs should i install?",
                    pack_opts,
                    selected=pre_packs,
                    hint="hit enter to install all three.",
                    in_stream=in_stream,
                    out_stream=out,
                )
            )
            cfg["packs"] = {k: k in chosen_packs for k in config.PACK_KEYS}

        # Optional engineering mode
        if getattr(opts, "mode", None) is not None:
            cfg["mode"] = opts.mode.strip()
        else:
            modes = _available_modes()
            if modes:
                say()
                mode_opts = [
                    ("", "none", "just the shared defaults, no extra engineering mode")
                ] + [(m, m, f"bundled mode skill ({m})") for m in modes]
                current_mode = cfg.get("mode", "") if cfg.get("mode", "") in modes else ""
                cfg["mode"] = theme.ask_choice(
                    "want to turn on a bundled engineering mode?",
                    mode_opts,
                    default=current_mode,
                    hint="totally optional; you can switch or clear this any time.",
                    in_stream=in_stream,
                    out_stream=out,
                )

    # 5. Optional t3 thread activity
    if getattr(opts, "t3", None) is not None:
        cfg["t3_activity"] = bool(opts.t3)
    else:
        say()
        has_t3 = (base_home / ".t3").is_dir()
        t3_default = bool(existing.get("t3_activity")) if existing.get("configured") else marker.is_file()
        t3_hint = (
            "found ~/.t3 on this machine. tinderbox works great without t3 either way."
            if has_t3
            else "tinderbox works great without t3; leave this off unless you use the t3 sidebar."
        )
        cfg["t3_activity"] = theme.ask_confirm(
            "enable optional t3 thread activity tracking?",
            default=t3_default,
            hint=t3_hint,
            in_stream=in_stream,
            out_stream=out,
        )

    # 6. Updates
    if getattr(opts, "updates", None):
        cfg["updates"]["mode"] = opts.updates
    else:
        say()
        update_opts = [
            (key, spec["label"], spec["detail"])
            for key, spec in config.UPDATE_MODES.items()
        ]
        cfg["updates"]["mode"] = theme.ask_choice(
            "how do you want updates handled?",
            update_opts,
            default=cfg.get("updates", {}).get("mode", "notify"),
            in_stream=in_stream,
            out_stream=out,
        )

    # 7. Summary box & confirm
    say()
    summary: list[str] = [
        theme.kv(
            "agents",
            ", ".join(cfg["harnesses"]) if cfg["harnesses"] else "none (cli + preferences only)",
            tone="accent",
            stream=out,
        ),
        theme.kv(
            "preferences",
            f"{cfg['preferences']['activation']}, {cfg['preferences']['default_scope']} scope, {cfg['preferences']['storage']}",
            tone="text",
            stream=out,
        ),
    ]
    if cfg["harnesses"]:
        on_defs = sum(1 for v in cfg["defaults"].values() if v)
        summary.append(
            theme.kv(
                "defaults",
                f"{on_defs}/{len(config.DEFAULTS_CATALOG)} enabled",
                tone="text",
                stream=out,
            )
        )
        on_packs = [k.replace("_", " ") for k, v in cfg["packs"].items() if v]
        summary.append(
            theme.kv(
                "skill packs",
                ", ".join(on_packs) if on_packs else "none",
                tone="text_dim",
                stream=out,
            )
        )
        if cfg.get("mode"):
            summary.append(theme.kv("mode", cfg["mode"], tone="secondary", stream=out))
        if "antigravity" in cfg["harnesses"] and shutil.which("context7-mcp"):
            summary.append(
                theme.kv(
                    "context7 mcp",
                    "wire into ~/.gemini/config/mcp_config.json",
                    tone="text_dim",
                    stream=out,
                )
            )
    if pending_pg_url:
        summary.append(
            theme.kv(
                "postgres",
                store.redact(pending_pg_url) or "configured",
                tone="text_dim",
                stream=out,
            )
        )
    summary.append(
        theme.kv(
            "updates",
            cfg.get("updates", {}).get("mode", "notify"),
            tone="text_dim",
            stream=out,
        )
    )
    summary.append(
        theme.kv(
            "t3 activity",
            "on" if cfg["t3_activity"] else "off",
            tone="text_dim",
            stream=out,
        )
    )
    summary.append(
        theme.kv(
            "backups",
            "~/.local/share/tinderbox/backup/<timestamp> (only if anything is replaced)",
            tone="muted",
            stream=out,
        )
    )
    if dry_run:
        summary.append(
            theme.kv("dry run", "preview only, nothing will be written", tone="warning", stream=out)
        )

    say(theme.box(summary, title="setup plan", stream=out))
    say()

    if not getattr(opts, "yes", False):
        if not theme.ask_confirm(
            "looks good? ready to install?",
            default=True,
            in_stream=in_stream,
            out_stream=out,
        ):
            say(theme.note("cancelled. nothing was changed.", stream=out))
            return {"ok": True, "cancelled": True, "_rendered": True}

    result = apply_setup(
        cfg,
        dry_run=dry_run,
        home=base_home,
        pg_url=pending_pg_url,
        explicit_storage=True,
    )
    say()
    say(theme.section("dry run preview" if dry_run else "installed", stream=out))
    for step in result["steps"]:
        say(theme.status_line(step["state"], step["label"], step.get("detail", ""), stream=out))
    for warning in result["warnings"]:
        say(theme.warn(warning, stream=out))
    if result.get("backup"):
        say(theme.kv("backup", result["backup"], tone="muted", stream=out))
    if result.get("next"):
        say()
        say(theme.hint(result["next"], stream=out))

    result["_rendered"] = True
    return result


# ---------------------------------------------------------------------------
# Cross-platform pure-Python installer engine
# ---------------------------------------------------------------------------


def _backup_relpath(target: Path) -> Path:
    resolved = target.resolve(strict=False)
    parts = [part for part in resolved.parts[1:] if part not in ("", "/", "\\")]
    drive = re.sub(r"[^A-Za-z0-9._-]+", "_", resolved.drive).strip("_") if resolved.drive else ""
    if drive:
        return Path(drive, *parts)
    return Path(*parts)


def _same_dir(src: Path, dst: Path) -> bool:
    if not src.is_dir() or not dst.is_dir() or dst.is_symlink():
        return False
    dcmp = filecmp.dircmp(src, dst)
    if dcmp.left_only or dcmp.right_only or dcmp.funny_files or dcmp.diff_files:
        return False
    if dcmp.common_files:
        _, mismatch, errors = filecmp.cmpfiles(src, dst, dcmp.common_files, shallow=False)
        if mismatch or errors:
            return False
    for sub in dcmp.common_dirs:
        if not _same_dir(src / sub, dst / sub):
            return False
    return True


def _is_symlink_to(dest: Path, target: Path) -> bool:
    if not dest.is_symlink():
        return False
    try:
        return dest.resolve(strict=False) == target.resolve(strict=False)
    except OSError:
        return False


def _stash(
    target: Path,
    backup_dir: Path,
    dry_run: bool,
    backup_used: list[bool],
) -> bool:
    if not target.exists() and not target.is_symlink():
        return False
    if dry_run:
        return True
    dest = backup_dir / _backup_relpath(target)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() or dest.is_symlink():
        dest = dest.with_name(f"{dest.name}.{time.time_ns()}")
    shutil.move(str(target), str(dest))
    backup_used[0] = True
    return True


def _copy_tree(
    src: Path,
    dest: Path,
    backup_dir: Path,
    dry_run: bool,
    backup_used: list[bool],
) -> str:
    if dest.is_dir() and not dest.is_symlink() and _same_dir(src, dest):
        return "unchanged"
    if dest.exists() or dest.is_symlink():
        _stash(dest, backup_dir, dry_run, backup_used)
    if dry_run:
        return "copy"
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dest, symlinks=True)
    return "copied"


def _link_or_copy(
    src: Path,
    dest: Path,
    backup_dir: Path,
    dry_run: bool,
    backup_used: list[bool],
) -> str:
    if _is_symlink_to(dest, src):
        return "unchanged"
    if src.is_dir() and dest.is_dir() and not dest.is_symlink() and _same_dir(src, dest):
        return "unchanged"
    if (
        src.is_file()
        and dest.is_file()
        and not dest.is_symlink()
        and common.digest(src) == common.digest(dest)
    ):
        return "unchanged"
    if dest.exists() or dest.is_symlink():
        _stash(dest, backup_dir, dry_run, backup_used)
    if dry_run:
        return "link"
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.symlink(src, dest, target_is_directory=src.is_dir())
        return "linked"
    except OSError:
        if src.is_dir():
            shutil.copytree(src, dest, symlinks=True)
        else:
            shutil.copy2(src, dest)
        return "copied"


def _place_skill_for_harnesses(
    src: Path,
    skill_name: str,
    harnesses: list[str],
    base_home: Path,
    backup_dir: Path,
    dry_run: bool,
    backup_used: list[bool],
) -> Path | None:
    """Place one skill directory across selected harnesses. Returns canonical copy path."""
    if not harnesses:
        return None
    if "codex" in harnesses:
        canonical_root = base_home / ".agents/skills"
    else:
        canonical_root = base_home / ".local/share/tinderbox/skills"
    canonical = canonical_root / skill_name
    _copy_tree(src, canonical, backup_dir, dry_run, backup_used)

    for h in harnesses:
        spec = config.HARNESS_MAP[h]
        dest = base_home / spec["skills_dir"] / skill_name
        if dest == canonical:
            continue
        _link_or_copy(canonical, dest, backup_dir, dry_run, backup_used)
    return canonical


def _has_cached_workflow(harness_dir: Path, expected_digest: str) -> bool:
    cache_root = harness_dir / "plugins/cache/tinderbox/tinderbox"
    if not cache_root.is_dir():
        return False
    return any(
        p.is_file() and common.digest(p) == expected_digest
        for p in cache_root.glob("*/skills/delivery/workflows.md")
    )


def _try_plugin_cli(
    exe: str,
    commands: list[list[str]],
    env: dict[str, str],
) -> tuple[bool, str | None]:
    exe_path = shutil.which(exe)
    if not exe_path:
        return False, None
    last_err = None
    for idx, cmd in enumerate(commands):
        resolved_cmd = [exe_path, *cmd[1:]]
        try:
            proc = subprocess.run(
                resolved_cmd,
                capture_output=True,
                text=True,
                env=env,
                timeout=30,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            return False, f"{exe} plugin install failed ({exc})"
        if proc.returncode != 0:
            # Marketplace registration can return non-zero if already added; keep going to install step.
            if idx == 0 and len(commands) > 1:
                last_err = (proc.stderr or proc.stdout or "").strip()
                continue
            detail = (proc.stderr or proc.stdout or last_err or f"exit {proc.returncode}").strip()
            first_line = detail.splitlines()[0] if detail else f"exit {proc.returncode}"
            return False, f"{exe} plugin install skipped ({first_line})"
    return True, None


def _install_upstream(
    harnesses: list[str],
    base_home: Path,
    share_dir: Path,
    backup_dir: Path,
    dry_run: bool,
    backup_used: list[bool],
    env: dict[str, str],
) -> tuple[dict[str, str], list[str]]:
    sources_path = common.ROOT / "upstream/sources.json"
    if not sources_path.is_file():
        return {"state": "skip", "label": "upstream skills", "detail": "no upstream manifest"}, []

    if not shutil.which("git"):
        msg = "git is not on PATH; skipped pinned upstream skills."
        return {"state": "warn", "label": "upstream skills", "detail": "skipped (git not found)"}, [msg]

    manifest = json.loads(sources_path.read_text(encoding="utf-8"))
    local_skills = common.ROOT / "skills"
    overlays_root = common.ROOT / "upstream/overlays"
    warnings: list[str] = []
    installed_names: list[str] = []

    for entry in manifest.get("skills", []):
        source = str(entry.get("source", ""))
        if not source.startswith(("https://", "file://")):
            continue
        pin = str(entry.get("pin", "")).strip()
        raw_skills = entry.get("skills") or []
        wanted = [
            k
            for k in raw_skills
            if isinstance(k, dict)
            and k.get("name")
            and k.get("path")
            and not (local_skills / k["name"]).is_dir()
        ]
        if not wanted:
            continue

        clean_url = source.rstrip("/")
        if clean_url.endswith(".git"):
            clean_url = clean_url[:-4]
        parts = [p for p in clean_url.split("/") if p]
        slug = f"{parts[-1]}-{parts[-2]}" if len(parts) >= 2 else parts[-1]
        slug = re.sub(r"[^A-Za-z0-9._-]+", "-", slug)
        repo_dir = share_dir / "sources" / slug

        if not dry_run:
            try:
                if not (repo_dir / ".git").is_dir():
                    repo_dir.parent.mkdir(parents=True, exist_ok=True)
                    subprocess.run(
                        ["git", "clone", "-q", source, str(repo_dir)],
                        check=True,
                        capture_output=True,
                        text=True,
                        env=env,
                        timeout=60,
                    )
                has_pin = (
                    subprocess.run(
                        ["git", "-C", str(repo_dir), "cat-file", "-e", f"{pin}^{{commit}}"],
                        capture_output=True,
                        text=True,
                        env=env,
                        timeout=15,
                    ).returncode
                    == 0
                )
                if not has_pin:
                    fetch_proc = subprocess.run(
                        ["git", "-C", str(repo_dir), "fetch", "-q", "origin", pin],
                        capture_output=True,
                        text=True,
                        env=env,
                        timeout=60,
                    )
                    if fetch_proc.returncode != 0:
                        subprocess.run(
                            ["git", "-C", str(repo_dir), "fetch", "-q", "origin"],
                            check=True,
                            capture_output=True,
                            text=True,
                            env=env,
                            timeout=60,
                        )
                subprocess.run(
                    [
                        "git",
                        "-C",
                        str(repo_dir),
                        "-c",
                        "advice.detachedHead=false",
                        "checkout",
                        "-q",
                        pin,
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                    env=env,
                    timeout=30,
                )
            except (OSError, subprocess.SubprocessError) as exc:
                name = entry.get("name") or source
                warnings.append(f"could not fetch upstream '{name}' ({exc}); skipped.")
                continue

        for k in wanted:
            skill_name = k["name"]
            src_skill = repo_dir / k["path"]
            if dry_run:
                installed_names.append(skill_name)
                continue
            if not src_skill.is_dir():
                warnings.append(f"upstream skill '{skill_name}' missing at {k['path']}; skipped.")
                continue
            overlay_dir = overlays_root / skill_name
            if overlay_dir.is_dir():
                with tempfile.TemporaryDirectory() as stage_tmp:
                    staged = Path(stage_tmp) / skill_name
                    shutil.copytree(src_skill, staged, symlinks=True)
                    shutil.copytree(overlay_dir, staged, dirs_exist_ok=True)
                    _place_skill_for_harnesses(
                        staged,
                        skill_name,
                        harnesses,
                        base_home,
                        backup_dir,
                        dry_run,
                        backup_used,
                    )
            else:
                _place_skill_for_harnesses(
                    src_skill,
                    skill_name,
                    harnesses,
                    base_home,
                    backup_dir,
                    dry_run,
                    backup_used,
                )
            installed_names.append(skill_name)

    if installed_names:
        state = "warn" if warnings else "ok"
        detail = f"{len(installed_names)} skill(s) pinned"
        if dry_run:
            detail = f"would fetch {len(installed_names)} skill(s)"
        return {"state": state, "label": "upstream skills", "detail": detail}, warnings
    if warnings:
        return {"state": "warn", "label": "upstream skills", "detail": "offline or fetch failed"}, warnings
    return {"state": "skip", "label": "upstream skills", "detail": "all covered locally"}, []


def _ensure_tb_shim(
    base_home: Path,
    backup_dir: Path,
    dry_run: bool,
    backup_used: list[bool],
) -> tuple[dict[str, str] | None, list[str]]:
    src_tb = common.ROOT / "bin/tb"
    if not src_tb.is_file():
        return None, []
    warnings: list[str] = []
    if not common.is_windows():
        env_bin = os.environ.get("TINDERBOX_BIN_DIR", "").strip()
        bin_dir = Path(env_bin).expanduser() if env_bin else base_home / ".local/bin"
        shim = bin_dir / "tb"
        _link_or_copy(src_tb, shim, backup_dir, dry_run, backup_used)
        path_entries = os.environ.get("PATH", "").split(os.pathsep)
        on_path = str(bin_dir) in path_entries
        hint_dir = str(bin_dir) if env_bin else "~/.local/bin"
        # Wire every installed shell, even when this one already has the
        # directory: fish skips ~/.profile, where distros usually add it.
        results = shellpath.ensure(bin_dir, home=base_home, dry_run=dry_run)
        for r in results:
            if r["state"].startswith("failed"):
                warnings.append(f"could not add {hint_dir} to PATH in {r['file']} ({r['state']})")
        shells = shellpath.summary(results)
        if on_path:
            detail = str(shim)
        elif shells:
            detail = f"{shim} (on PATH for {shells} in new terminals)"
        else:
            detail = f"{shim} (add {hint_dir} to PATH)"
        return {"state": "ok", "label": "tb cli", "detail": detail}, warnings
    if shutil.which("tb"):
        return {"state": "ok", "label": "tb cli", "detail": "on PATH"}, warnings
    warnings.append("tb is not on PATH yet; re-run install.ps1 to add it.")
    return {"state": "warn", "label": "tb cli", "detail": "not on PATH"}, warnings


def apply_setup(
    cfg: dict[str, Any],
    dry_run: bool = False,
    home: Path | str | None = None,
    pg_url: str | None = None,
    explicit_storage: bool = False,
) -> dict[str, Any]:
    """Install tinderbox across selected harnesses using pure Python (Linux/macOS/Windows)."""
    validated = config._validate(cfg)
    if validated.get("mode"):
        startup.render(validated["mode"])
    if (
        validated["preferences"]["storage"] == "postgres"
        and pg_url is not None
        and not store.valid_url(pg_url)
    ):
        raise ValueError(
            "Give a postgres:// URL or a libpq string such as service=tinderbox"
        )

    base_home = Path(home) if home is not None else Path.home()
    cfg_path = base_home / ".config/tinderbox/config.json"
    share_dir = base_home / ".local/share/tinderbox"
    backup_dir = share_dir / "backup" / time.strftime("%Y%m%d-%H%M%S")
    backup_used = [False]

    harnesses = list(validated["harnesses"])
    packs = dict(validated["packs"])
    steps: list[dict[str, str]] = []
    warnings: list[str] = []

    sub_env = dict(os.environ, HOME=str(base_home))
    if common.is_windows():
        sub_env["USERPROFILE"] = str(base_home)

    # 1. Core skills
    if harnesses and packs.get("core_skills", True):
        skills_root = common.ROOT / "skills"
        skill_dirs = (
            [
                d
                for d in sorted(skills_root.iterdir())
                if d.is_dir() and (d / "SKILL.md").is_file()
            ]
            if skills_root.is_dir()
            else []
        )
        for skill_dir in skill_dirs:
            _place_skill_for_harnesses(
                skill_dir,
                skill_dir.name,
                harnesses,
                base_home,
                backup_dir,
                dry_run,
                backup_used,
            )
        steps.append(
            {
                "state": "ok",
                "label": "core skills",
                "detail": f"{len(skill_dirs)} skills for {', '.join(harnesses)}",
            }
        )
    else:
        reason = "no agents selected" if not harnesses else "disabled"
        steps.append({"state": "skip", "label": "core skills", "detail": reason})

    # 2. Workflow plugin / workflow skills
    if harnesses and packs.get("workflow_plugin", True):
        wf_root = common.ROOT / "plugins/tinderbox/skills"
        wf_dirs = (
            [
                d
                for d in sorted(wf_root.iterdir())
                if d.is_dir() and (d / "SKILL.md").is_file()
            ]
            if wf_root.is_dir()
            else []
        )
        wf_digest = (
            common.digest(wf_root / "delivery/workflows.md")
            if (wf_root / "delivery/workflows.md").is_file()
            else ""
        )
        fallback_harnesses: list[str] = []
        skip_cli = bool(os.environ.get("TB_SKIP_PLUGIN_CLI"))

        for h in harnesses:
            spec = config.HARNESS_MAP[h]
            if h == "claude":
                ok_plugin = False
                if not dry_run and not skip_cli:
                    ok_plugin, w = _try_plugin_cli(
                        "claude",
                        [
                            ["claude", "plugin", "marketplace", "add", str(common.ROOT)],
                            ["claude", "plugin", "install", "tinderbox@tinderbox"],
                        ],
                        sub_env,
                    )
                    if w:
                        warnings.append(w)
                    if ok_plugin and wf_digest:
                        ok_plugin = _has_cached_workflow(base_home / spec["config_dir"], wf_digest)
                if not ok_plugin:
                    fallback_harnesses.append(h)
            elif h == "codex":
                ok_plugin = False
                if not dry_run and not skip_cli:
                    ok_plugin, w = _try_plugin_cli(
                        "codex",
                        [
                            ["codex", "plugin", "marketplace", "add", str(common.ROOT)],
                            ["codex", "plugin", "add", "tinderbox@tinderbox"],
                        ],
                        sub_env,
                    )
                    if w:
                        warnings.append(w)
                    if ok_plugin and wf_digest:
                        ok_plugin = _has_cached_workflow(base_home / spec["config_dir"], wf_digest)
                if not ok_plugin:
                    fallback_harnesses.append(h)
            else:
                fallback_harnesses.append(h)

        for wf_dir in wf_dirs:
            _place_skill_for_harnesses(
                wf_dir,
                wf_dir.name,
                fallback_harnesses,
                base_home,
                backup_dir,
                dry_run,
                backup_used,
            )

        steps.append(
            {
                "state": "ok",
                "label": "workflow skills",
                "detail": ", ".join(d.name for d in wf_dirs) or "none",
            }
        )
    else:
        reason = "no agents selected" if not harnesses else "disabled"
        steps.append({"state": "skip", "label": "workflow skills", "detail": reason})

    # 3. Pinned upstream skills
    if harnesses and packs.get("upstream_skills", True):
        up_step, up_warnings = _install_upstream(
            harnesses,
            base_home,
            share_dir,
            backup_dir,
            dry_run,
            backup_used,
            sub_env,
        )
        steps.append(up_step)
        warnings.extend(up_warnings)
    else:
        reason = "no agents selected" if not harnesses else "disabled"
        steps.append({"state": "skip", "label": "upstream skills", "detail": reason})

    # 4. Managed router block (+ optional mode block)
    if harnesses:
        targets = [
            base_home / config.HARNESS_MAP[h]["config_dir"] / config.HARNESS_MAP[h]["rules_file"]
            for h in harnesses
        ]
        router_results = router_gen.install_router(
            targets,
            cfg=validated,
            mode=validated.get("mode", ""),
            backup=backup_dir,
            dry_run=dry_run,
        )
        if any(row.get("backup") for row in router_results):
            backup_used[0] = True
        actions = {row["action"] for row in router_results}
        verb = "unchanged" if actions == {"unchanged"} else "wired"
        steps.append(
            {
                "state": "ok",
                "label": "router rules",
                "detail": f"{verb} for {', '.join(harnesses)}",
            }
        )
    else:
        steps.append(
            {
                "state": "skip",
                "label": "router rules",
                "detail": "no agents selected (cli + preferences only)",
            }
        )

    # 5. Antigravity Context7 MCP (when context7-mcp is available)
    if "antigravity" in harnesses:
        c7 = shutil.which("context7-mcp")
        if c7:
            mcp_path = base_home / ".gemini/config/mcp_config.json"
            existing_raw = ""
            parse_error = False
            data: Any = {}
            if mcp_path.is_file():
                try:
                    existing_raw = mcp_path.read_text(encoding="utf-8")
                    data = json.loads(existing_raw) if existing_raw.strip() else {}
                except (OSError, ValueError):
                    parse_error = True
                if not parse_error and not isinstance(data, dict):
                    parse_error = True

            if parse_error:
                warnings.append(
                    f"skipped context7 mcp: {mcp_path} is not a valid json object; left untouched."
                )
                steps.append(
                    {
                        "state": "warn",
                        "label": "context7 mcp",
                        "detail": "existing mcp_config.json is invalid; left untouched",
                    }
                )
            else:
                servers = data.get("mcpServers")
                needs_write: bool | None = False
                if servers is None:
                    data["mcpServers"] = {"context7": {"command": c7, "args": []}}
                    needs_write = True
                elif isinstance(servers, dict):
                    if "context7" not in servers:
                        servers["context7"] = {"command": c7, "args": []}
                        needs_write = True
                else:
                    warnings.append(
                        f"skipped context7 mcp: mcpServers in {mcp_path} is not a json object; left untouched."
                    )
                    steps.append(
                        {
                            "state": "warn",
                            "label": "context7 mcp",
                            "detail": "mcpServers is invalid; left untouched",
                        }
                    )
                    needs_write = None

                if needs_write is True:
                    if not dry_run:
                        mcp_path.parent.mkdir(parents=True, exist_ok=True)
                        if mcp_path.is_file() and existing_raw:
                            b_dest = backup_dir / _backup_relpath(mcp_path)
                            b_dest.parent.mkdir(parents=True, exist_ok=True)
                            shutil.copy2(mcp_path, b_dest)
                            backup_used[0] = True
                        payload = json.dumps(data, indent=2) + "\n"
                        fd, tmp_path = tempfile.mkstemp(
                            dir=mcp_path.parent,
                            prefix=mcp_path.name + ".",
                            suffix=".tmp",
                        )
                        try:
                            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                                fh.write(payload)
                            os.replace(tmp_path, mcp_path)
                        except BaseException:
                            try:
                                os.unlink(tmp_path)
                            except OSError:
                                pass
                            raise
                    steps.append(
                        {
                            "state": "ok",
                            "label": "context7 mcp",
                            "detail": "wired for antigravity",
                        }
                    )
                elif needs_write is False:
                    steps.append(
                        {
                            "state": "ok",
                            "label": "context7 mcp",
                            "detail": "already configured",
                        }
                    )
        else:
            steps.append(
                {
                    "state": "skip",
                    "label": "context7 mcp",
                    "detail": "context7-mcp not on PATH",
                }
            )

    # 6. Storage backend preference
    storage = validated["preferences"]["storage"]
    backend_file = base_home / ".config/tinderbox/database.backend"
    url_file = base_home / ".config/tinderbox/database.url"
    current_backend = ""
    if backend_file.is_file():
        try:
            current_backend = backend_file.read_text(encoding="utf-8").strip()
        except OSError:
            current_backend = ""
    env_pg_url = os.environ.get("TINDERBOX_DATABASE_URL", "").strip()

    def _try_switch_postgres(candidate_url: str, *, save_url: bool) -> None:
        redacted = store.redact(candidate_url) or "postgres"
        if dry_run:
            steps.append({"state": "ok", "label": "storage", "detail": f"postgres ({redacted})"})
            return
        try:
            db = store.open_postgres(candidate_url, force=True)
            try:
                store.ensure_schema(db)
                remote_rows = sum(
                    db.one(f"SELECT count(*) AS n FROM {t}")["n"] for t in store.TABLES
                )
            finally:
                db.close()
        except Exception:
            validated["preferences"]["storage"] = "sqlite"
            warnings.append(
                f"could not connect to postgres ({redacted}); check the connection string, "
                "permissions, and server access. "
                + (
                    "connection was not saved; run `tb db set postgres` once reachable."
                    if save_url
                    else "kept sqlite active; run `tb db status` once reachable."
                )
            )
            steps.append(
                {
                    "state": "warn",
                    "label": "storage",
                    "detail": "postgres unreachable (not switched)",
                }
            )
            return
        if save_url:
            store.write_private(url_file, candidate_url + "\n")
        local_rows = _local_sqlite_rows(base_home)
        switch = not local_rows or remote_rows > 0
        if switch:
            store.write_private(backend_file, "postgres\n")
            if local_rows and remote_rows:
                warnings.append(
                    f"postgres already had data, so {local_rows} local sqlite row(s) were not copied."
                )
            steps.append(
                {
                    "state": "ok",
                    "label": "storage",
                    "detail": f"postgres ({redacted})",
                }
            )
        else:
            validated["preferences"]["storage"] = "sqlite"
            warnings.append(
                f"local sqlite holds {local_rows} row(s) and postgres is empty; "
                + ("saved postgres url but " if save_url else "")
                + "kept sqlite active. run `tb db migrate --to postgres` to copy them and switch."
            )
            steps.append(
                {
                    "state": "warn",
                    "label": "storage",
                    "detail": f"saved {redacted} (run `tb db migrate --to postgres`)",
                }
            )

    if storage == "sqlite":
        if not dry_run and current_backend == "postgres" and explicit_storage:
            store.write_private(backend_file, "sqlite\n")
        steps.append({"state": "ok", "label": "storage", "detail": "local sqlite"})
    elif pg_url:
        _try_switch_postgres(pg_url, save_url=True)
    else:
        if env_pg_url:
            redacted = store.redact(env_pg_url) or "postgres"
            steps.append({"state": "ok", "label": "storage", "detail": f"postgres env ({redacted})"})
        elif url_file.is_file():
            if current_backend == "postgres":
                steps.append({"state": "ok", "label": "storage", "detail": "postgres"})
            else:
                saved_url = ""
                try:
                    saved_url = url_file.read_text(encoding="utf-8").strip()
                except OSError:
                    saved_url = ""
                if saved_url:
                    _try_switch_postgres(saved_url, save_url=False)
                else:
                    validated["preferences"]["storage"] = "sqlite"
                    warnings.append(
                        "postgres url file is empty; run `tb db set postgres` first."
                    )
                    steps.append(
                        {
                            "state": "warn",
                            "label": "storage",
                            "detail": "postgres (run `tb db set postgres` to add url)",
                        }
                    )
        else:
            warnings.append(
                "postgres selected without a connection string yet; run `tb db set postgres` next."
            )
            steps.append(
                {
                    "state": "warn",
                    "label": "storage",
                    "detail": "postgres (run `tb db set postgres` to add url)",
                }
            )

    # 7. Optional t3 thread activity marker
    marker = base_home / ".config/tinderbox/thread-activity.enabled"
    if validated["t3_activity"]:
        if not dry_run:
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.touch()
        steps.append({"state": "ok", "label": "t3 activity", "detail": "enabled"})
    else:
        if not dry_run and marker.exists():
            marker.unlink(missing_ok=True)
        steps.append({"state": "skip", "label": "t3 activity", "detail": "off"})

    # 8. `tb` CLI shim
    shim_step, shim_warnings = _ensure_tb_shim(base_home, backup_dir, dry_run, backup_used)
    if shim_step is not None:
        steps.append(shim_step)
    warnings.extend(shim_warnings)

    # 9. Save config.json
    if not dry_run:
        saved = config.save_config(validated, path=cfg_path)
    else:
        saved = validated
    steps.append(
        {
            "state": "ok",
            "label": "config",
            "detail": str(cfg_path) if not dry_run else f"would write {cfg_path}",
        }
    )

    return {
        "ok": True,
        "dry_run": dry_run,
        "harnesses": list(saved["harnesses"]),
        "preferences": dict(saved["preferences"]),
        "mode": saved["mode"],
        "t3_activity": saved["t3_activity"],
        "steps": steps,
        "warnings": warnings,
        "backup": str(backup_dir) if backup_used[0] else None,
        "next": "open a fresh agent session, or run `tb doctor` to check everything.",
    }
