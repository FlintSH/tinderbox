import json
import shutil
import statistics
import startup
import subprocess
import sys
import time
from pathlib import Path

from common import CONFIG, ROOT, STATE, digest, git, identity, project, save


def profile():
    file = project() / ".tinderbox/project.json"
    if file.exists():
        return json.loads(file.read_text())
    alias = CONFIG / "projects.json"
    chosen = json.loads(alias.read_text()).get(identity()) if alias.exists() else None
    if chosen:
        return json.loads((ROOT / "profiles" / (chosen + ".json")).read_text())
    if (project() / "gradlew").is_file():
        return {"gradle": [["./gradlew", "check"]]}
    if (project() / "pom.xml").is_file():
        return {
            "maven": [["./mvnw" if (project() / "mvnw").exists() else "mvn", "verify"]]
        }
    package = project() / "package.json"
    if package.exists():
        data = json.loads(package.read_text())
        manager = data.get("packageManager", "").split("@")[0]
        if not manager:
            manager = next(
                (
                    m
                    for m, f in [
                        ("pnpm", "pnpm-lock.yaml"),
                        ("bun", "bun.lock"),
                        ("yarn", "yarn.lock"),
                    ]
                    if (project() / f).exists()
                ),
                "npm",
            )
        return {
            key: [[manager, "run", key]]
            for key in ["lint", "typecheck", "test", "build"]
            if key in data.get("scripts", {})
        }
    return {}


def verify(args):
    groups = profile()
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


def doctor(args):
    from sharing import Client, bridge

    home = Path.home()
    agents = {}
    for name, exe, base, rules in [
        ("claude", "claude", ".claude", "CLAUDE.md"),
        ("codex", "codex", ".codex", "AGENTS.md"),
        ("opencode", "opencode", ".config/opencode", "AGENTS.md"),
        ("antigravity", "agy", ".gemini/config", "AGENTS.md"),
    ]:
        d = home / base
        skills = home / ".agents/skills" if name == "codex" else d / "skills"
        missing = [
            s
            for s in ["learn", "share-file", "flint-mode"]
            if not (skills / s / "SKILL.md").is_file()
        ]
        override = d / "AGENTS.override.md"
        effective = override if name == "codex" and override.is_file() and override.stat().st_size else d / rules
        text = effective.read_text() if effective.is_file() else ""
        installed = (ROOT / "router/core.md").read_text() in text
        try:
            mode, _ = startup.extract(text)
            current = startup.render(mode) in text
        except ValueError:
            mode, current = None, False
        if name in ("claude", "codex"):
            candidates = list(
                (d / "plugins/cache/tinderbox/tinderbox").glob(
                    "*/skills/delivery/workflows.md"
                )
            )
        else:
            candidates = [skills / "delivery/workflows.md"]
        native = any(
            p.exists()
            and digest(p)
            == digest(ROOT / "plugins/tinderbox/skills/delivery/workflows.md")
            for p in candidates
        )
        agents[name] = dict(
            cli=bool(shutil.which(exe)),
            router=installed,
            mode=mode,
            mode_current=current,
            missing=missing,
            native=native,
        )
    connected = None
    if args.online:
        with Client() as c:
            connected = {"create_upload_url", "get_file"} <= {
                r["name"] for r in c.send("tools/list", {})["tools"]
            }
    return dict(
        agents=agents,
        bridge=bridge().is_file(),
        sharing=connected,
        ok=len({r["mode"] for r in agents.values()}) == 1 and all(
            r["mode_current"] and r["cli"] and r["router"] and r["native"] and not r["missing"]
            for r in agents.values()
        )
        and connected is not False,
    )
