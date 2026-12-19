"""User configuration for tinderbox setup, harnesses, preferences and defaults."""

import json
import re
import shutil
from pathlib import Path

import common

HARNESSES = (
    {
        "id": "claude",
        "label": "claude code",
        "exe": "claude",
        "config_dir": ".claude",
        "rules_file": "CLAUDE.md",
        "skills_dir": ".claude/skills",
        "plugin": True,
    },
    {
        "id": "codex",
        "label": "codex",
        "exe": "codex",
        "config_dir": ".codex",
        "rules_file": "AGENTS.md",
        "skills_dir": ".agents/skills",
        "plugin": True,
    },
    {
        "id": "opencode",
        "label": "opencode",
        "exe": "opencode",
        "config_dir": ".config/opencode",
        "rules_file": "AGENTS.md",
        "skills_dir": ".config/opencode/skills",
        "plugin": False,
    },
    {
        "id": "antigravity",
        "label": "antigravity",
        "exe": "agy",
        "config_dir": ".gemini/config",
        "rules_file": "AGENTS.md",
        "skills_dir": ".gemini/config/skills",
        "plugin": False,
    },
)

HARNESS_MAP = {spec["id"]: spec for spec in HARNESSES}

PREFERENCE_MODES = {
    "two-tasks": {
        "label": "after 2 separate tasks",
        "detail": (
            "wait until a correction shows up in 2 independent tasks before "
            "auto-activating (explicit rules apply right away)"
        ),
        "threshold": 2,
    },
    "one-task": {
        "label": "after 1 task",
        "detail": "activate preferences on the first recorded correction",
        "threshold": 1,
    },
    "explicit-only": {
        "label": "explicit only",
        "detail": "only activate preferences you explicitly mark lasting (--explicit)",
        "threshold": None,
    },
}

UPDATE_MODES = {
    "notify": {
        "label": "notify when a new release is out",
        "detail": (
            "checks quietly in the background once a day and tells you to run tb update"
        ),
    },
    "auto": {
        "label": "auto-update",
        "detail": "installs new releases automatically on clean installs",
    },
    "off": {
        "label": "off",
        "detail": "no background checks; run tb update yourself anytime",
    },
}

DEFAULTS_CATALOG = (
    {
        "id": "deliver",
        "label": "deliver end to end",
        "detail": "implement, test, and verify instead of handing back half-done work",
        "default": True,
        "rule": (
            "Deliver the whole ask: implement, validate, document and finish the "
            "requested delivery. Make reasonable, reversible decisions instead of "
            "handing work back."
        ),
    },
    {
        "id": "visual_qa",
        "label": "browser visual qa",
        "detail": "validate frontend changes in a real headless browser with screenshots",
        "default": True,
        "rule": (
            "Validate every frontend change in a real browser, headless. A PR that "
            "changes UI includes reviewed screenshots or a demo of the actual "
            "rendered change in its body, covering desktop and mobile where "
            "relevant, at URLs a reviewer can open. Local paths, test output, "
            "prose or component fixtures alone don't count. Use disposable data "
            "and label simulations honestly. If capture or upload is blocked, "
            "report it and leave evidence explicitly incomplete. Derive coverage "
            "from the changed flows."
        ),
    },
    {
        "id": "worktrees",
        "label": "isolated worktrees",
        "detail": "one git worktree per task so agents don't step on each other",
        "default": True,
        "rule": (
            "Use an isolated worktree per task, or an explicitly agreed "
            "shared-worktree ownership plan. Don't touch other agents' files or "
            "background processes."
        ),
    },
    {
        "id": "identity",
        "label": "preserve product identity",
        "detail": "polish existing surfaces without unasked wholesale redesigns",
        "default": True,
        "rule": "Always preserve product identity. An uplift is not a wholesale redesign.",
    },
    {
        "id": "pr_follow_through",
        "label": "pr follow-through",
        "detail": "monitor ci, inline comments, and review bots through completion",
        "default": True,
        "rule": (
            "Follow any PR you open or are asked to fix to completion: CI, inline "
            "and out-of-diff review comments, and review bot results on the "
            "current head. Don't manufacture completion or loop forever on an "
            "unavailable service."
        ),
    },
    {
        "id": "git_asked",
        "label": "git actions only when asked",
        "detail": "never commit, push, merge, or release without explicit sign-off",
        "default": True,
        "rule": (
            "Only commit, push, merge, release or deploy when the current request "
            "asks. Earlier messages are not standing authorization."
        ),
    },
    {
        "id": "official_docs",
        "label": "repo & official docs",
        "detail": "verify actual dependency versions and official docs instead of guessing",
        "default": True,
        "rule": (
            "Back decisions with the repository being worked on and official docs. "
            "Check the actual dependency and API versions; use Context7 when "
            "installed for version-sensitive questions."
        ),
    },
    {
        "id": "ui_content",
        "label": "tighten ui copy",
        "detail": "run ui-content before building and again on the rendered screen",
        "default": True,
        "rule": (
            "When you create UI, or are asked to clean up a screen's content, use "
            "the `ui-content` skill before building and again on the rendered "
            "result: what goes on the screen, in what order, in which words. "
            "Don't trim existing content unasked."
        ),
    },
    {
        "id": "share_files",
        "label": "share files via verified links",
        "detail": "hand over deliverables as verified links instead of local paths",
        "default": True,
        "rule": (
            "Use `share-file` whenever you offer the user a file. Give them a "
            "verified share link unless the item is extremely small or trivial."
        ),
    },
    {
        "id": "swarm",
        "label": "swarm on max-parallel asks",
        "detail": "use swarm only when asked for maximum parallelism, normal delegation otherwise",
        "default": True,
        "rule": (
            "Use `swarm` when the user asks to swarm a task or to parallelize as "
            "much as possible. Ordinary requests for parallel work keep normal "
            "delegation."
        ),
    },
)

DEFAULTS_MAP = {item["id"]: item for item in DEFAULTS_CATALOG}
PACK_KEYS = ("core_skills", "workflow_plugin", "upstream_skills")


def config_path(path=None):
    if path is not None:
        return Path(path)
    return common.CONFIG / "config.json"


def default_config():
    return {
        "version": 1,
        "configured": False,
        "harnesses": [],
        "preferences": {
            "activation": "two-tasks",
            "default_scope": "global",
            "storage": "sqlite",
        },
        "defaults": {item["id"]: item["default"] for item in DEFAULTS_CATALOG},
        "packs": {
            "core_skills": True,
            "workflow_plugin": True,
            "upstream_skills": True,
        },
        "updates": {
            "mode": "notify",
        },
        "mode": "",
        "t3_activity": False,
        "theme": "fl1nt",
    }


def detect_harnesses(home=None):
    base = Path(home) if home is not None else Path.home()
    found = {}
    for spec in HARNESSES:
        config_dir = base / spec["config_dir"]
        rules_path = config_dir / spec["rules_file"]
        skills_path = base / spec["skills_dir"]
        cli = bool(shutil.which(spec["exe"]))
        dir_exists = config_dir.is_dir() or skills_path.is_dir()
        found[spec["id"]] = {
            "cli": cli,
            "dir_exists": dir_exists,
            "detected": cli or dir_exists,
            "rules_path": str(rules_path),
            "skills_path": str(skills_path),
        }
    return found


def _merge(raw):
    cfg = default_config()
    if not isinstance(raw, dict):
        return cfg
    if isinstance(raw.get("version"), int) and not isinstance(raw.get("version"), bool):
        cfg["version"] = raw["version"]
    if isinstance(raw.get("configured"), bool):
        cfg["configured"] = raw["configured"]
    if isinstance(raw.get("harnesses"), list):
        cfg["harnesses"] = list(
            dict.fromkeys(h for h in raw["harnesses"] if h in HARNESS_MAP)
        )
    prefs = raw.get("preferences")
    if isinstance(prefs, dict):
        if prefs.get("activation") in PREFERENCE_MODES:
            cfg["preferences"]["activation"] = prefs["activation"]
        if prefs.get("default_scope") in ("global", "project"):
            cfg["preferences"]["default_scope"] = prefs["default_scope"]
        if prefs.get("storage") in ("sqlite", "postgres"):
            cfg["preferences"]["storage"] = prefs["storage"]
    defs = raw.get("defaults")
    if isinstance(defs, dict):
        for item in DEFAULTS_CATALOG:
            key = item["id"]
            if isinstance(defs.get(key), bool):
                cfg["defaults"][key] = defs[key]
    packs = raw.get("packs")
    if isinstance(packs, dict):
        for key in PACK_KEYS:
            if isinstance(packs.get(key), bool):
                cfg["packs"][key] = packs[key]
    updates = raw.get("updates")
    if isinstance(updates, dict):
        if updates.get("mode") in UPDATE_MODES:
            cfg["updates"]["mode"] = updates["mode"]
    if isinstance(raw.get("mode"), str):
        cfg["mode"] = raw["mode"].strip()
    if isinstance(raw.get("t3_activity"), bool):
        cfg["t3_activity"] = raw["t3_activity"]
    if isinstance(raw.get("theme"), str) and raw["theme"].strip():
        cfg["theme"] = raw["theme"].strip()
    return cfg


def load(path=None):
    target = config_path(path)
    if not target.is_file():
        return default_config()
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default_config()
    return _merge(raw)


def _validate(cfg):
    if not isinstance(cfg, dict):
        raise ValueError("Config must be a mapping")
    merged = default_config()
    if "harnesses" in cfg:
        raw_h = cfg["harnesses"]
        if not isinstance(raw_h, (list, tuple)):
            raise ValueError("harnesses must be a list")
        unknown = [h for h in raw_h if h not in HARNESS_MAP]
        if unknown:
            raise ValueError(f"Unknown harness(es): {', '.join(map(str, unknown))}")
        merged["harnesses"] = list(dict.fromkeys(raw_h))
    if "preferences" in cfg:
        prefs = cfg["preferences"]
        if not isinstance(prefs, dict):
            raise ValueError("preferences must be a mapping")
        if "activation" in prefs:
            if prefs["activation"] not in PREFERENCE_MODES:
                raise ValueError(f"Invalid activation mode: {prefs['activation']}")
            merged["preferences"]["activation"] = prefs["activation"]
        if "default_scope" in prefs:
            if prefs["default_scope"] not in ("global", "project"):
                raise ValueError(f"Invalid default_scope: {prefs['default_scope']}")
            merged["preferences"]["default_scope"] = prefs["default_scope"]
        if "storage" in prefs:
            if prefs["storage"] not in ("sqlite", "postgres"):
                raise ValueError(f"Invalid storage backend: {prefs['storage']}")
            merged["preferences"]["storage"] = prefs["storage"]
    if "defaults" in cfg:
        defs = cfg["defaults"]
        if not isinstance(defs, dict):
            raise ValueError("defaults must be a mapping")
        for key, value in defs.items():
            if key not in DEFAULTS_MAP:
                raise ValueError(f"Unknown default rule: {key}")
            if not isinstance(value, bool):
                raise ValueError(f"Default '{key}' must be a boolean")
            merged["defaults"][key] = value
    if "packs" in cfg:
        packs = cfg["packs"]
        if not isinstance(packs, dict):
            raise ValueError("packs must be a mapping")
        for key, value in packs.items():
            if key not in PACK_KEYS:
                raise ValueError(f"Unknown pack: {key}")
            if not isinstance(value, bool):
                raise ValueError(f"Pack '{key}' must be a boolean")
            merged["packs"][key] = value
    if "updates" in cfg:
        updates = cfg["updates"]
        if not isinstance(updates, dict):
            raise ValueError("updates must be a mapping")
        if "mode" in updates:
            if updates["mode"] not in UPDATE_MODES:
                raise ValueError(f"Invalid update mode: {updates['mode']}")
            merged["updates"]["mode"] = updates["mode"]
    if "mode" in cfg:
        mode = cfg["mode"]
        if not isinstance(mode, str):
            raise ValueError("mode must be a string")
        mode = mode.strip()
        if mode and not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", mode):
            raise ValueError(f"Invalid mode name: {mode}")
        merged["mode"] = mode
    if "t3_activity" in cfg:
        if not isinstance(cfg["t3_activity"], bool):
            raise ValueError("t3_activity must be a boolean")
        merged["t3_activity"] = cfg["t3_activity"]
    if "theme" in cfg:
        theme = cfg["theme"]
        if not isinstance(theme, str) or not theme.strip():
            raise ValueError("theme must be a non-empty string")
        merged["theme"] = theme.strip()
    merged["version"] = 1
    merged["configured"] = True
    return merged


def save_config(cfg, path=None):
    merged = _validate(cfg)
    common.save(config_path(path), merged)
    return merged


def reset(path=None):
    config_path(path).unlink(missing_ok=True)
    return default_config()


def preference_threshold(cfg=None):
    data = load() if cfg is None else cfg
    mode = data.get("preferences", {}).get("activation", "two-tasks")
    spec = PREFERENCE_MODES.get(mode, PREFERENCE_MODES["two-tasks"])
    return spec["threshold"]


def default_scope(cfg=None):
    data = load() if cfg is None else cfg
    scope = data.get("preferences", {}).get("default_scope", "global")
    return scope if scope in ("global", "project") else "global"


def update_mode(cfg=None):
    data = load() if cfg is None else cfg
    mode = data.get("updates", {}).get("mode", "notify")
    return mode if mode in UPDATE_MODES else "notify"


def configured_harnesses(cfg=None):
    data = load() if cfg is None else cfg
    if not data.get("configured"):
        return []
    return [h for h in data.get("harnesses", []) if h in HARNESS_MAP]


def is_default_router(cfg=None):
    data = load() if cfg is None else cfg
    prefs = data.get("preferences", {})
    if prefs.get("activation", "two-tasks") != "two-tasks":
        return False
    if prefs.get("default_scope", "global") != "global":
        return False
    packs = data.get("packs", {})
    if not packs.get("workflow_plugin", True):
        return False
    defs = data.get("defaults", {})
    return all(
        defs.get(item["id"], item["default"]) is True for item in DEFAULTS_CATALOG
    )
