import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import compare
import database
import learning
import sharing
import startup
import telemetry
import work
from common import CONFIG, ROOT, identity, save


def skill(args):
    path = startup.bundled(args.name)
    body = path.read_text()
    if args.name == "delivery":
        body += "\n" + path.with_name("workflows.md").read_text()
    return telemetry.Raw(body)


def run_eval(args):
    if args.live:
        if not 2 <= args.rounds <= 10:
            raise ValueError("Use 2 to 10 rounds")
        clients = args.agent or list(compare.CLIENTS)
        result = compare.compare(clients, args.rounds, args.baseline)
        return dict(
            ok=all(
                "error" not in row
                and (row["variant"] != "candidate" or all(row["decisions"].values()))
                for group in result.values()
                for row in group
            ),
            runs=result,
            scores=compare.summarize(result),
        )
    suite = ROOT / "evals"
    cmd = [sys.executable, "-m", "unittest", "discover", "-s", str(suite), "-v"]
    return dict(ok=subprocess.run(cmd, cwd=ROOT).returncode == 0, suite="offline")


def bind(args):
    file = CONFIG / "projects.json"
    data = json.loads(file.read_text()) if file.exists() else {}
    data[identity()] = args.profile
    save(file, data)
    return dict(profile=args.profile)


def telemetry_run(args):
    return {
        "decisions": telemetry.decisions,
        "hook": telemetry.hook,
        "import": telemetry.import_t3,
        "export": telemetry.export,
        "erase": telemetry.erase,
    }[args.action](args)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(
        description="Personal engineering workflows and verification"
    )
    cmds = parser.add_subparsers(dest="cmd", required=True)

    def sub(name, fun, help):
        p = cmds.add_parser(name, help=help)
        p.set_defaults(run=fun)
        return p

    p = sub("skill", skill, "Read a bundled skill")
    p.add_argument("name")
    p = sub("learn", learning.run, "Record, list or undo private preferences")
    learning.register(p)
    p = sub(
        "decision",
        lambda a: telemetry.decision(a, learning.lookup),
        "Record what a preference or skill changed in this task",
    )
    p.add_argument("source", help="preference:KEY or skill:NAME")
    acts = p.add_mutually_exclusive_group(required=True)
    for action in telemetry.ACTIONS:
        acts.add_argument("--" + action, metavar="TARGET")
    p.add_argument("--from", dest="from_value", metavar="TEXT")
    p.add_argument("--to", dest="to_value", metavar="TEXT")
    p.add_argument("--what", metavar="TEXT")
    p.add_argument("--note", metavar="TEXT")
    p = sub("telemetry", telemetry_run, "Read, export or erase private telemetry")
    t = p.add_subparsers(dest="action", required=True)
    t.add_parser("decisions", help="Decisions recorded in this thread")
    t.add_parser("import", help="Bring skill usage over from T3, for every provider")
    t.add_parser("hook", help="No-op kept for older Claude Code hook configs")
    e = t.add_parser("export", help="Rows from the stable views")
    e.add_argument("--view", choices=["all", "usage", "decisions", "stats"], default="all")
    e.add_argument("--since", help="UTC date or time")
    e.add_argument("--format", choices=["ndjson", "json"], default="ndjson")
    e = t.add_parser("erase", help="Delete usage and decisions")
    which = e.add_mutually_exclusive_group(required=True)
    which.add_argument("--thread", action="store_true")
    which.add_argument("--project", action="store_true")
    which.add_argument("--all", action="store_true")
    e.add_argument("--yes", action="store_true")
    p = sub("db", database.run, "Choose, check or migrate the lessons and telemetry store")
    database.register(p)
    p = sub(
        "share",
        lambda a: sharing.share(a.file, a.visibility, a.new),
        "Upload a deliverable and verify its stable link",
    )
    p.add_argument("file", type=Path)
    p.add_argument("--visibility", choices=["public", "private"])
    p.add_argument(
        "--new",
        action="store_true",
        help="Create another copy after checking existing uploads",
    )
    p = sub("bind", bind, "Select a private verification profile for this checkout")
    p.add_argument(
        "profile", choices=[f.stem for f in (ROOT / "profiles").glob("*.json")]
    )
    p = sub("verify", work.verify, "Run named checks in a trusted project")
    p.add_argument("groups", nargs="*")
    p.add_argument("--plan", action="store_true")
    p.add_argument("--repeat", type=int, default=1)
    p = sub("evidence", work.evidence, "Hash and inspect artifacts")
    p.add_argument("files", type=Path, nargs="+")
    p.add_argument("--ui", action="store_true")
    p.add_argument("--video", action="store_true")
    p = sub("review", work.review, "Local diff or read-only PR snapshot")
    p.add_argument("--repo")
    p.add_argument("--pr", type=int)
    p.add_argument("--base")
    p = sub("handoff", work.handoff, "Save or recall a private branch handoff")
    for flag in ["next", "verified", "blocker"]:
        p.add_argument("--" + flag)
    p = sub("doctor", work.doctor, "Check the four agent installations")
    p.add_argument("--online", action="store_true")
    p = sub(
        "eval", run_eval, "Offline behavior tests or opt-in paired agent comparison"
    )
    p.add_argument("--live", action="store_true")
    p.add_argument("--agent", action="append", choices=compare.CLIENTS)
    p.add_argument("--rounds", type=int, default=2)
    p.add_argument("--baseline", type=Path)
    a = parser.parse_args()
    if a.cmd == "review" and bool(a.repo) != bool(a.pr):
        parser.error("Use --repo and --pr together")
    try:
        result = a.run(a)
        if isinstance(result, telemetry.Raw):
            sys.stdout.write(result)
            return
        print(json.dumps(result, indent=2, default=str))
        if isinstance(result, dict) and result.get("ok") is False:
            sys.exit(1)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as e:
        print(json.dumps({"ok": False, "error": str(e)}), file=sys.stderr)
        sys.exit(1)
