"""Private correction history. Each observation refers to a distinct user task."""

import hashlib
import re
import sqlite3

import learn_activity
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
    cmds.add_parser("activity", help="Show private learning events for this thread")
    cmds.add_parser("applied", help="Mark one active preference as used").add_argument(
        "key"
    )
    for action in ["undo", "restore"]:
        cmds.add_parser(action).add_argument("id", type=int)


def run(args):
    if args.action == "activity":
        return learn_activity.history()
    token = learn_activity.thread()
    events = []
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
                        re.IGNORECASE,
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
            changed = db.execute(
                """INSERT INTO lessons(key,rule,scope,task,explicit,proof) VALUES (?,?,?,?,?,?)
                ON CONFLICT(scope,key,task) DO UPDATE SET explicit=max(explicit,excluded.explicit)
                WHERE lessons.undone=0 AND lessons.rule=excluded.rule
                AND lessons.explicit < excluded.explicit""",
                (args.key, args.rule, scope, task, args.explicit, args.check),
            )
            if token and changed.rowcount:
                observation = db.execute(
                    "SELECT id FROM lessons WHERE scope=? AND key=? AND task=?",
                    (scope, args.key, task),
                ).fetchone()
                events.append(change_event(db, "recorded", observation["id"]))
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
            undone = args.action == "undo"
            if db.execute(
                "UPDATE lessons SET undone=? WHERE id=? AND undone!=?",
                (undone, args.id, undone),
            ).rowcount:
                if token:
                    events.append(change_event(db, args.action, args.id))
            elif not db.execute(
                "SELECT 1 FROM lessons WHERE id=?", (args.id,)
            ).fetchone():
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
        result = [
            dict(r, active=bool(r["explicit"] or r["observations"] >= 2))
            for r in rows
            if args.action not in ("list", "applied")
            or r["explicit"]
            or r["observations"] >= 2
        ]

        if args.action == "applied":
            result = [row for row in result if row["key"] == args.key]
            if len(result) != 1:
                raise ValueError("Expected exactly one active preference for this key")
        if token and args.action in ("list", "applied"):
            event = "retrieved" if args.action == "list" else "applied"
            events = [
                (event, row["key"], max(map(int, row["ids"].split(","))), True)
                for row in result
            ]
    learn_activity.log(token, events)
    return result


def change_event(db, event, observation_id):
    # Snapshot whether this rule remains active, even after undoing one observation.
    row = db.execute(
        """SELECT a.key, count(b.id) >= 2 OR coalesce(max(b.explicit),0) AS active
           FROM lessons a LEFT JOIN lessons b ON b.scope=a.scope AND b.key=a.key
           AND b.rule=a.rule AND b.undone=0 WHERE a.id=? GROUP BY a.id""",
        (observation_id,),
    ).fetchone()
    return event, row["key"], observation_id, bool(row["active"])
