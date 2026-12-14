"""Private correction history. Each observation refers to a distinct user task."""

import hashlib
import re
import sqlite3

from common import STATE, identity


def register(parser):
    cmds = parser.add_subparsers(dest="action", required=True)
    add = cmds.add_parser("record")
    add.add_argument("key")
    add.add_argument("rule")
    add.add_argument(
        "--task", required=True, help="Stable source task ID (hashed locally)"
    )
    add.add_argument(
        "--explicit",
        action="store_true",
        help="User explicitly made this a lasting preference",
    )
    add.add_argument("--project", action="store_true", help="Limit to this repository")
    add.add_argument(
        "--check",
        default="judgment",
        help="Reference to the check or workflow, never executed",
    )
    cmds.add_parser("list")
    cmds.add_parser("history")
    for action in ["undo", "restore"]:
        cmds.add_parser(action).add_argument("id", type=int)


def run(args):
    STATE.mkdir(parents=True, mode=0o700, exist_ok=True)
    with sqlite3.connect(STATE / "lessons.db", timeout=10) as db:
        db.row_factory = sqlite3.Row
        db.execute("""CREATE TABLE IF NOT EXISTS lessons (
            id INTEGER PRIMARY KEY, key TEXT, rule TEXT, scope TEXT, task TEXT,
            explicit INTEGER, proof TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP,
            undone INTEGER DEFAULT 0, UNIQUE(scope,key,task))""")
        db.execute("BEGIN IMMEDIATE")
        here = identity()
        if args.action == "record":
            if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,63}", args.key):
                raise ValueError("Use a short, stable lowercase key")
            for s in [args.rule, args.check]:
                if (
                    not s.strip()
                    or len(s) > 400
                    or re.search(
                        r"[\r\n]|Bearer |flr_|ghp_|github_pat_|\bsk-[a-zA-Z0-9_-]{12,}|://|/(?:home|Users)/|password\s*=",
                        s,
                        re.I,
                    )
                ):
                    raise ValueError(
                        "Use one short, sanitized preference and check reference"
                    )
            scope = here if args.project else "global"
            task = hashlib.sha256(args.task.strip().encode()).hexdigest()
            if not args.task.strip():
                raise ValueError("Missing task ID")
            previous = db.execute(
                "SELECT rule FROM lessons WHERE key=? AND scope=? AND undone=0",
                (args.key, scope),
            ).fetchone()
            if previous and previous["rule"] != args.rule:
                raise ValueError(
                    "Reuse the exact existing rule for a repeat. Undo conflicting records first."
                )
            db.execute(
                """INSERT INTO lessons(key,rule,scope,task,explicit,proof) VALUES (?,?,?,?,?,?)
                ON CONFLICT(scope,key,task) DO UPDATE SET explicit=max(explicit,excluded.explicit)
                WHERE lessons.undone=0 AND lessons.rule=excluded.rule""",
                (args.key, args.rule, scope, task, args.explicit, args.check),
            )
        elif args.action in ("undo", "restore"):
            if (
                args.action == "restore"
                and db.execute(
                    """SELECT 1 FROM lessons a JOIN lessons b ON
              a.scope=b.scope AND a.key=b.key AND a.rule!=b.rule WHERE a.id=? AND b.undone=0""",
                    (args.id,),
                ).fetchone()
            ):
                raise ValueError("Conflicting active rule")
            if not db.execute(
                "UPDATE lessons SET undone=? WHERE id=?",
                (args.action == "undo", args.id),
            ).rowcount:
                raise ValueError("Unknown observation")
        if args.action == "history":
            return [
                dict(r)
                for r in db.execute(
                    "SELECT id,key,scope,rule,proof,explicit,created,undone FROM lessons ORDER BY id"
                )
            ]
        rows = db.execute(
            """SELECT key,scope,rule,count(*) as observations,max(explicit) as explicit,
                          group_concat(id) as ids,group_concat(distinct proof) as checks
                          FROM lessons WHERE undone=0 AND scope IN ('global',?)
                          GROUP BY key,scope,rule ORDER BY key""",
            (here,),
        )
        return [
            dict(r, active=bool(r["explicit"] or r["observations"] >= 2))
            for r in rows
            if args.action != "list" or r["explicit"] or r["observations"] >= 2
        ]
