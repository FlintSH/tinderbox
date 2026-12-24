import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path

import config
import router_gen
import startup
import store
from common import CONFIG, ROOT, STATE, digest, git, identity, project, save


LOCKFILES = {
    "pnpm-lock.yaml": "pnpm",
    "bun.lock": "bun",
    "bun.lockb": "bun",
    "yarn.lock": "yarn",
    "package-lock.json": "npm",
}
RUNNERS = {"pnpx": "pnpm", "bunx": "bun", "npx": "npm"}


def package_json(root):
    """The root package.json, or an empty dict when absent or unreadable."""
    try:
        data = json.loads((root / "package.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def package_managers(root):
    """Package managers this repository declares, by field first, then lockfile."""
    declared = str(package_json(root).get("packageManager") or "").split("@")[0]
    if declared:
        return [declared]
    return list(dict.fromkeys(m for f, m in LOCKFILES.items() if (root / f).exists()))


def resolve_profile():
    """(checks, where they came from) for the current repository."""
    root = project()
    file = root / ".tinderbox/project.json"
    if file.exists():
        return json.loads(file.read_text(encoding="utf-8")), ".tinderbox/project.json"
    alias = CONFIG / "projects.json"
    chosen = json.loads(alias.read_text()).get(identity()) if alias.exists() else None
    bound = ROOT / "profiles" / f"{chosen}.json"
    # A profile that has moved into its repository leaves old bindings behind.
    if chosen and bound.is_file():
        return json.loads(bound.read_text(encoding="utf-8")), f"profiles/{chosen}.json"
    if (root / "gradlew").is_file():
        return {"gradle": [["./gradlew", "check"]]}, "detected"
    if (root / "pom.xml").is_file():
        maven = "./mvnw" if (root / "mvnw").exists() else "mvn"
        return {"maven": [[maven, "verify"]]}, "detected"
    if (root / "package.json").exists():
        manager = (package_managers(root) or ["npm"])[0]
        scripts = package_json(root).get("scripts", {})
        return {
            key: [[manager, "run", key]]
            for key in ["lint", "typecheck", "test", "build"]
            if key in scripts
        }, "detected"
    return {}, None


def profile():
    return resolve_profile()[0]


def stale_checks(groups, root):
    """Reasons the named checks no longer match the repository they run in."""
    issues = []
    managers = package_managers(root)
    scripts = package_json(root).get("scripts") or {}
    if not isinstance(groups, dict):
        return issues
    for name, commands in groups.items():
        for cmd in commands if isinstance(commands, list) else []:
            if not isinstance(cmd, list) or not cmd or not all(isinstance(x, str) for x in cmd):
                continue
            # Commands aimed at another folder follow that folder's package manager.
            if any(re.match(r"(--prefix|--cwd|--dir|-C)(=|$)", x) for x in cmd):
                continue
            manager = RUNNERS.get(cmd[0], cmd[0])
            if manager in LOCKFILES.values() and managers and manager not in managers:
                issues.append(
                    f"{name}: uses {cmd[0]}, but this repository uses {' and '.join(managers)}"
                )
            if (
                cmd[0] in LOCKFILES.values()
                and len(cmd) > 2
                and cmd[1] == "run"
                and scripts
                and not cmd[2].startswith("-")
                and cmd[2] not in scripts
                and not (root / cmd[2]).exists()
            ):
                issues.append(f"{name}: package.json has no {cmd[2]} script")
            for arg in cmd[1:]:
                if re.fullmatch(r"[\w@.-]+(/[\w@.-]+)+\.(test|spec)\.\w+", arg) and not (root / arg).exists():
                    issues.append(f"{name}: {arg} no longer exists")
    return list(dict.fromkeys(issues))


def verify_skill(root):
    """The repository's own verify skill, relative to its root."""
    for base in (".agents/skills", ".claude/skills"):
        path = root / base / "verify/SKILL.md"
        if path.is_file():
            return path.relative_to(root).as_posix()
    return None


def project_health():
    """What `tb doctor` reports about the repository it runs in. Advisory only."""
    if not git("rev-parse", "--show-toplevel"):
        return None
    root = project()
    try:
        groups, source = resolve_profile()
        issues = stale_checks(groups, root)
    except (OSError, ValueError) as error:
        source, issues = None, [f"checks could not be read: {error}"]
    return dict(checks=source, verify_skill=verify_skill(root), stale=issues)


def verify(args):
    groups = profile()
    if not groups and args.plan:
        return dict(
            groups={},
            note="No tinderbox checks here. Run the repository's own test, lint and build commands.",
        )
    if not groups:
        raise ValueError(
            "No checks found. Configure .tinderbox/project.json or a private project profile."
        )
    plan = {k: groups[k] for k in args.groups or groups.keys()}
    if not plan or any(
        not isinstance(cmds, list)
        or not cmds
        or any(
            not isinstance(cmd, list)
            or not cmd
            or not all(isinstance(s, str) and s for s in cmd)
            for cmd in cmds
        )
        for cmds in plan.values()
    ):
        raise ValueError("Expected named groups of nonempty argument arrays")
    for issue in stale_checks(plan, project()):
        print(f"tinderbox: stale check, {issue}", file=sys.stderr)
    if args.plan:
        return plan
    if not 1 <= args.repeat <= 30:
        raise ValueError("Use 1 to 30 repetitions")
    rows = []
    for group, commands in plan.items():
        durations = []
        for _ in range(args.repeat):
            start = time.monotonic()
            for cmd in commands:
                rc = subprocess.run(cmd, cwd=project(), stdout=sys.stderr).returncode
                if rc:
                    return dict(ok=False, group=group, exit=rc, completed=rows)
            durations.append(round(time.monotonic() - start, 3))
        rows.append(
            dict(
                group=group,
                seconds=durations,
                median=statistics.median(durations),
                spread=max(durations) - min(durations),
            )
        )
    return dict(ok=True, head=git("rev-parse", "HEAD"), checks=rows)


def inspect(path):
    if not path.is_file() or not path.stat().st_size:
        raise ValueError("Evidence is missing or empty")
    entry = dict(name=path.name, size=path.stat().st_size, sha256=digest(path))
    if path.suffix.lower() in {
        ".mp4",
        ".webm",
        ".mov",
        ".jpg",
        ".jpeg",
        ".png",
        ".webp",
        ".gif",
        ".wav",
        ".mp3",
    }:
        data = json.loads(
            subprocess.check_output(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-show_entries",
                    "format=duration:stream=codec_type,width,height,codec_name,duration",
                    "-of",
                    "json",
                    str(path.resolve()),
                ],
                stderr=subprocess.PIPE,
            )
        )
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-xerror",
                "-i",
                str(path.resolve()),
                "-map",
                "0:v?",
                "-map",
                "0:a?",
                "-f",
                "null",
                "-",
            ],
            stderr=subprocess.PIPE,
            check=True,
        )
        entry.update(data)
    return entry


def evidence(args):
    rows = [inspect(p) for p in args.files]
    if args.ui:
        widths = [
            s["width"] for r in rows for s in r.get("streams", []) if s.get("width")
        ]
        if not any(w <= 600 for w in widths) or not any(w >= 1024 for w in widths):
            raise ValueError("Need narrow and wide captures at 1x scale")
    if args.video:
        for row in rows:
            kinds = {s["codec_type"] for s in row.get("streams", [])}
            if (
                not {"video", "audio"} <= kinds
                or float(row.get("format", {}).get("duration", 0)) <= 0
            ):
                raise ValueError("Expected a decodable timed video with audio")
    result = dict(
        head=git("rev-parse", "HEAD"),
        files=rows,
        review="Inspect content and transitions separately",
    )
    target = STATE / "evidence" / identity() / f"{time.time_ns()}.json"
    save(target, result)
    return dict(result, manifest=str(target))


def handoff(args):
    branch = git("branch", "--show-current")
    work = (
        STATE
        / "handoffs"
        / identity()
        / (project().name + "-" + digest_name(branch or str(project())) + ".json")
    )
    if args.next is None:
        return json.loads(work.read_text())
    row = dict(
        branch=branch,
        head=git("rev-parse", "HEAD"),
        changed=git("status", "--short").splitlines(),
        next=args.next,
        verified=args.verified,
        blocker=args.blocker,
    )
    save(work, row)
    return row


def digest_name(name):
    import hashlib

    return hashlib.sha256(name.encode()).hexdigest()[:16]


def review(args):
    script = ROOT / "plugins/tinderbox/skills/pr-follow-through/scripts/pr-status.py"
    if args.repo:
        return json.loads(
            subprocess.check_output(
                [sys.executable, str(script), "--repo", args.repo, "--pr", str(args.pr)]
                + (["--wait", str(args.wait)] if args.wait else [])
            )
        )
    cmd = ["git", "diff", "--check"] + (
        [args.base + "...HEAD"] if args.base else ["HEAD"]
    )
    rc = subprocess.run(cmd, stdout=sys.stderr).returncode
    return dict(
        ok=rc == 0,
        head=git("rev-parse", "HEAD"),
        scope=cmd,
        changed=git("status", "--short").splitlines(),
        stat=git("diff", "--stat", cmd[-1]),
        limit="Whitespace and change inventory only",
    )


def _check_storage():
    url = store.target()
    backend = "postgres" if url else "sqlite"
    target = (
        store.redact(url)
        if url
        else str(store.SQLITE).replace(str(Path.home()), "~")
    )
    reachable = False
    error = None
    try:
        if url:
            db = store.open_postgres(url, force=True)
            try:
                db.one("SELECT 1 AS ok")
                reachable = True
            finally:
                db.close()
        elif store.SQLITE.is_file():
            db = store.open_sqlite()
            try:
                db.one("SELECT 1 AS ok")
                reachable = True
            finally:
                db.close()
        else:
            ancestor = store.SQLITE.parent
            while not ancestor.exists() and ancestor.parent != ancestor:
                ancestor = ancestor.parent
            reachable = ancestor.is_dir() and os.access(ancestor, os.W_OK | os.X_OK)
    except Exception as exc:
        reachable = False
        error = str(exc)
    info = dict(backend=backend, target=target, reachable=reachable)
    if error:
        info["error"] = error
    return info


def doctor(args):
    from sharing import Client, bridge

    home = Path.home()
    cfg = config.load()
    is_configured = bool(cfg.get("configured"))
    active_harnesses = (
        set(cfg.get("harnesses") or [])
        if is_configured
        else {spec["id"] for spec in config.HARNESSES}
    )
    expected_router = router_gen.render_core(cfg)
    expected_mode = cfg.get("mode") if is_configured else None
    workflows_digest = digest(ROOT / "plugins/tinderbox/skills/delivery/workflows.md")
    packs = cfg.get("packs") or {}
    want_skills = bool(packs.get("core_skills", True)) if is_configured else True
    want_workflow = bool(packs.get("workflow_plugin", True)) if is_configured else True

    agents = {}
    for spec in config.HARNESSES:
        name = spec["id"]
        exe = spec["exe"]
        d = home / spec["config_dir"]
        skills = home / spec["skills_dir"]
        override = d / "AGENTS.override.md"
        effective = (
            override
            if name == "codex" and override.is_file() and override.stat().st_size
            else d / spec["rules_file"]
        )
        text = effective.read_text(encoding="utf-8") if effective.is_file() else ""
        installed = expected_router in text
        try:
            mode, _ = startup.extract(text)
            current = startup.render(mode) in text
        except ValueError:
            mode, current = None, False
        if is_configured and expected_mode:
            mode_ok = current and mode == expected_mode
        else:
            mode_ok = current

        if want_skills:
            required_mode = cfg.get("mode") if is_configured else mode
            required_skills = ["learn", "share-file"] + (
                [required_mode] if required_mode else []
            )
        else:
            required_skills = []
        missing = [
            s for s in required_skills if not (skills / s / "SKILL.md").is_file()
        ]

        candidates = [skills / "delivery/workflows.md"]
        if spec.get("plugin"):
            candidates.extend(
                (d / "plugins/cache/tinderbox/tinderbox").glob(
                    "*/skills/delivery/workflows.md"
                )
            )
        native = any(p.exists() and digest(p) == workflows_digest for p in candidates)
        agents[name] = dict(
            configured=(name in active_harnesses) if is_configured else True,
            cli=bool(shutil.which(exe)),
            router=installed,
            mode=mode,
            mode_current=mode_ok,
            missing=missing,
            native=native,
            want_workflow=want_workflow,
        )

    connected = None
    if args.online:
        with Client() as c:
            connected = {"create_upload_url", "get_file"} <= {
                r["name"] for r in c.send("tools/list", {})["tools"]
            }

    storage = _check_storage()
    storage_ok = storage.get("reachable") is not False

    if is_configured:
        checked = [agents[h] for h in active_harnesses if h in agents]
        if not checked:
            ok = connected is not False and storage_ok
        else:
            ok = (
                len({r["mode"] for r in checked}) == 1
                and (
                    not expected_mode
                    or all(r["mode"] == expected_mode for r in checked)
                )
                and all(
                    r["mode_current"]
                    and r["router"]
                    and (r["native"] or not want_workflow)
                    and not r["missing"]
                    for r in checked
                )
                and connected is not False
                and storage_ok
            )
    else:
        ok = (
            len({r["mode"] for r in agents.values()}) == 1
            and all(
                r["mode_current"]
                and r["cli"]
                and r["router"]
                and r["native"]
                and not r["missing"]
                for r in agents.values()
            )
            and connected is not False
            and storage_ok
        )

    return dict(
        configured=is_configured,
        want_workflow=want_workflow,
        agents=agents,
        storage=storage,
        bridge=bridge().is_file(),
        sharing=connected,
        project=project_health(),
        ok=ok,
    )
