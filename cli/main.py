import argparse
import json
import subprocess
import sys
from pathlib import Path

import common
import compare
import config
import database
import learning
import setup
import sharing
import startup
import telemetry
import theme
import updates
import work
from common import CONFIG, ROOT, identity, save


def skill(args):
    path = startup.bundled(args.name)
    body = path.read_text(encoding="utf-8")
    if args.name == "delivery":
        body += "\n" + path.with_name("workflows.md").read_text(encoding="utf-8")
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
    if not suite.is_dir():
        raise ValueError("evals are only available in a git checkout of tinderbox")
    cmd = [sys.executable, "-m", "unittest", "discover", "-s", str(suite), "-v"]
    return dict(ok=subprocess.run(cmd, cwd=ROOT).returncode == 0, suite="offline")


def bind(args):
    file = CONFIG / "projects.json"
    data = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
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


def _attach_format_flags(parser):
    """Ensure every subparser accepts --json / --pretty and uses the styled help formatter."""
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for subparser in action.choices.values():
                if not any("--json" in a.option_strings for a in subparser._actions):
                    subparser.add_argument(
                        "--json",
                        action="store_true",
                        default=argparse.SUPPRESS,
                        help="output raw json",
                    )
                if not any("--pretty" in a.option_strings for a in subparser._actions):
                    subparser.add_argument(
                        "--pretty",
                        action="store_true",
                        default=argparse.SUPPRESS,
                        help="force styled terminal output",
                    )
                subparser.formatter_class = theme.FlintHelpFormatter
                _attach_format_flags(subparser)


def build_parser():
    parser = argparse.ArgumentParser(
        prog="tb",
        description="shared context layer for your agents",
        formatter_class=theme.FlintHelpFormatter,
    )
    parser.add_argument("--json", action="store_true", default=False, help="output raw json")
    parser.add_argument(
        "--pretty",
        action="store_true",
        default=False,
        help="force styled terminal output",
    )
    cmds = parser.add_subparsers(dest="cmd")

    def sub(name, fun, help_text):
        p = cmds.add_parser(
            name,
            help=help_text,
            formatter_class=theme.FlintHelpFormatter,
        )
        p.set_defaults(run=fun)
        return p

    p = sub("setup", setup.run, "walk through harnesses, preferences, and defaults")
    setup.register(p)
    p = sub("config", setup.config_cmd, "inspect or reset your tinderbox settings")
    setup.register_config(p)
    p = sub("update", updates.run, "check for or install a new tinderbox release")
    updates.register(p)
    p = sub("skill", skill, "read a bundled skill")
    p.add_argument("name")
    p = sub("learn", learning.run, "record, list, or undo private preferences")
    learning.register(p)
    p = sub(
        "decision",
        lambda a: telemetry.decision(a, learning.lookup),
        "record what a preference or skill changed in this task",
    )
    p.add_argument("source", help="preference:KEY or skill:NAME")
    acts = p.add_mutually_exclusive_group(required=True)
    for action in telemetry.ACTIONS:
        acts.add_argument("--" + action, metavar="TARGET", nargs="?", const="")
    p.add_argument("--from", dest="from_value", metavar="TEXT")
    p.add_argument("--to", dest="to_value", metavar="TEXT")
    p.add_argument("--what", metavar="TEXT")
    p.add_argument("--note", metavar="TEXT")
    p = sub("telemetry", telemetry_run, "read, export, or erase private telemetry")
    t = p.add_subparsers(dest="action", required=True)
    t.add_parser("decisions", help="decisions recorded in this thread")
    t.add_parser("import", help="bring skill usage over from t3, for every provider")
    t.add_parser("hook", help="no-op kept for older claude code hook configs")
    e = t.add_parser("export", help="rows from the stable views")
    e.add_argument("--view", choices=["all", "usage", "decisions", "stats"], default="all")
    e.add_argument("--since", help="utc date or time")
    e.add_argument("--format", choices=["ndjson", "json"], default="ndjson")
    e = t.add_parser("erase", help="delete usage and decisions")
    which = e.add_mutually_exclusive_group(required=True)
    which.add_argument("--thread", action="store_true")
    which.add_argument("--project", action="store_true")
    which.add_argument("--all", action="store_true")
    e.add_argument("--yes", action="store_true")
    p = sub("db", database.run, "choose, check, or migrate your lessons store")
    database.register(p)
    p = sub(
        "share",
        lambda a: sharing.share(a.file, a.visibility, a.new),
        "upload a deliverable and verify its link",
    )
    p.add_argument("file", type=Path)
    p.add_argument("--visibility", choices=["public", "private"])
    p.add_argument(
        "--new",
        action="store_true",
        help="create another copy after checking existing uploads",
    )
    p = sub("bind", bind, "pick a verification profile for this checkout")
    p.add_argument(
        "profile", choices=[f.stem for f in (ROOT / "profiles").glob("*.json")]
    )
    p = sub("verify", work.verify, "run named project checks")
    p.add_argument("groups", nargs="*")
    p.add_argument("--plan", action="store_true")
    p.add_argument("--repeat", type=int, default=1)
    p = sub("evidence", work.evidence, "hash and inspect media or file artifacts")
    p.add_argument("files", type=Path, nargs="+")
    p.add_argument("--ui", action="store_true")
    p.add_argument("--video", action="store_true")
    p = sub("review", work.review, "local diff check or read-only pr snapshot")
    p.add_argument("--repo")
    p.add_argument("--pr", type=int)
    p.add_argument("--base")
    p.add_argument("--wait", type=float, metavar="MINUTES", help="with --pr, wait for checks and the review bot")
    p = sub("handoff", work.handoff, "save or recall a private branch handoff")
    for flag in ["next", "verified", "blocker"]:
        p.add_argument("--" + flag)
    p = sub("doctor", work.doctor, "check your agent installs, skills, and router")
    p.add_argument("--online", action="store_true")
    p = sub(
        "eval", run_eval, "offline behavior tests or paired agent comparison"
    )
    p.add_argument("--live", action="store_true")
    p.add_argument("--agent", action="append", choices=compare.CLIENTS)
    p.add_argument("--rounds", type=int, default=2)
    p.add_argument("--baseline", type=Path)

    _attach_format_flags(parser)
    return parser


def compact(result):
    """JSON for agents. Lists get one row per line, so `head` and `grep` still work."""
    if isinstance(result, list) and result:
        return "[\n" + ",\n".join(json.dumps(row, default=str) for row in result) + "\n]"
    return json.dumps(result, default=str)


def main():
    common.safe_umask()
    theme.enable_windows_ansi()
    parser = build_parser()
    a = parser.parse_args()

    force_json = bool(getattr(a, "json", False))
    force_pretty = bool(getattr(a, "pretty", False))

    if not a.cmd:
        if theme.use_pretty(None, force_json=force_json, force_pretty=force_pretty):
            print(
                theme.render_overview(
                    version=updates.current_version(),
                    configured=config.load().get("configured", False),
                )
            )
            notice = updates.post_command_hook(None, True)
            if notice:
                print("\n" + notice)
            return
        if force_json:
            print(json.dumps({"ok": False, "error": "choose a command, or run `tb --help`"}))
        else:
            parser.print_help(sys.stderr)
        sys.exit(2)

    if a.cmd == "review" and bool(a.repo) != bool(a.pr):
        parser.error("Use --repo and --pr together")

    pretty = theme.use_pretty(
        a.cmd,
        getattr(a, "action", None),
        force_json=force_json,
        force_pretty=force_pretty,
    )
    a._pretty = pretty

    try:
        result = a.run(a)
        if a.cmd == "update" and getattr(a, "background_check", False):
            return
        if isinstance(result, telemetry.Raw):
            sys.stdout.write(result)
            return
        rendered = isinstance(result, dict) and bool(result.get("_rendered"))
        clean = (
            {k: v for k, v in result.items() if k != "_rendered"}
            if isinstance(result, dict) and "_rendered" in result
            else result
        )
        if pretty:
            if not rendered:
                print(theme.render_result(a.cmd, getattr(a, "action", None), clean))
            notice = updates.post_command_hook(a.cmd, True)
            if notice:
                print("\n" + notice)
        else:
            print(compact(clean))
        if isinstance(clean, dict) and clean.get("ok") is False:
            sys.exit(1)
    except KeyboardInterrupt:
        if pretty:
            print("\n" + theme.note("cancelled. nothing else was changed."), file=sys.stderr)
        else:
            print(json.dumps({"ok": False, "cancelled": True}), file=sys.stderr)
        sys.exit(130)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as e:
        if pretty:
            print(theme.render_error(str(e)), file=sys.stderr)
        else:
            print(json.dumps({"ok": False, "error": str(e)}), file=sys.stderr)
        sys.exit(1)
