"""Private correction history. Each observation refers to a distinct user task."""

import hashlib
import re
import sys
from contextlib import nullcontext

import config
import store
import telemetry
from common import identity


def register(parser):
    cmds = parser.add_subparsers(dest="action", required=True)
    add = cmds.add_parser("record", help="record a correction or lasting preference")
    add.add_argument("key")
    add.add_argument("rule")
    add.add_argument(
        "--task", required=True, help="stable source task id (hashed locally)"
    )
    add.add_argument(
        "--explicit",
        action="store_true",
        help="user explicitly made this a lasting preference",
    )
    scope = add.add_mutually_exclusive_group()
    scope.add_argument("--project", action="store_true", help="limit to this repository")
    scope.add_argument(
        "--global",
        dest="global_scope",
        action="store_true",
        help="apply across all repositories",
    )
    add.add_argument(
        "--check",
        default="judgment",
        help="reference to the check or workflow, never executed",
    )
    cmds.add_parser("list", help="list active preferences for this repository")
    cmds.add_parser("history", help="show all recorded preference observations")
    cmds.add_parser("activity", help="show private learning events for this thread")
    cmds.add_parser("applied", help="mark one active preference as used").add_argument(
        "key"
    )
    cmds.add_parser("undo", help="undo one recorded observation by id").add_argument(
        "id", type=int
    )
    cmds.add_parser("restore", help="restore an undone observation by id").add_argument(
        "id", type=int
    )


def params(args):
    """Resolve everything that depends on the caller, so a queued change replays the same."""
    here = identity()
    p = dict(action=args.action, here=here)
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
        if not args.task.strip():
            raise ValueError("Missing task ID")
        if args.project:
            scope = here
        elif getattr(args, "global_scope", False):
            scope = "global"
        else:
            scope = here if config.default_scope() == "project" else "global"
        p.update(
            key=args.key,
            rule=args.rule,
            scope=scope,
            task=hashlib.sha256(args.task.strip().encode()).hexdigest(),
            explicit=int(args.explicit),
            check=args.check,
            created=store.now(),
        )
    elif args.action in ("undo", "restore"):
        p["id"] = args.id
    elif args.action == "applied":
        p["key"] = args.key
    return p


def run(args):
    if args.action == "activity":
        return telemetry.activity()
    p = params(args)
    token = telemetry.thread()
    if args.action in ("list", "history"):
        rejected = store.rejected_lessons()
        if rejected:
            print(
                f"tinderbox: {len(rejected)} queued preference change(s) could not be applied. "
                "See tb db status.",
                file=sys.stderr,
            )
    try:
        db = store.connect()
    except store.Unavailable as error:
        return offline(p, token, error)
    writes = p["action"] in ("record", "undo", "restore")
    # Reads need no transaction; on Postgres that saves two round trips.
    with db.transaction(lock=True) if writes else nullcontext():
        result, events = apply(db, p, token)
    store.save_snapshot(db, getattr(db, "active_lessons", None))
    telemetry.log(events, token, db)
    return result


def apply(db, p, token):
    """Run one lesson command inside a transaction. Returns (result, events)."""
    action, events = p["action"], []
    if action == "record":
        previous = db.one(
            "SELECT rule FROM lessons WHERE key=? AND scope=? AND undone=0",
            (p["key"], p["scope"]),
        )
        if previous and previous["rule"] != p["rule"]:
            raise ValueError(
                "Reuse the exact existing rule for a repeat. Undo conflicting records first."
            )
        changed = db.run(
            """INSERT INTO lessons(key,rule,scope,task,explicit,proof,created) VALUES (?,?,?,?,?,?,?)
            ON CONFLICT(scope,key,task) DO UPDATE SET explicit=excluded.explicit
            WHERE lessons.undone=0 AND lessons.rule=excluded.rule
            AND lessons.explicit < excluded.explicit""",
            (
                p["key"],
                p["rule"],
                p["scope"],
                p["task"],
                p["explicit"],
                p["check"],
                p["created"],
            ),
        )
        if token and changed.rowcount:
            observation = db.one(
                "SELECT id FROM lessons WHERE scope=? AND key=? AND task=?",
                (p["scope"], p["key"], p["task"]),
            )
            events.append(change_event(db, "recorded", observation["id"]))
    elif action in ("undo", "restore"):
        if action == "restore" and db.one(
            """SELECT 1 AS hit FROM lessons a JOIN lessons b ON
              a.scope=b.scope AND a.key=b.key AND a.rule!=b.rule WHERE a.id=? AND b.undone=0""",
            (p["id"],),
        ):
            raise ValueError("Conflicting active rule")
        undone = int(action == "undo")
        if db.run(
            "UPDATE lessons SET undone=? WHERE id=? AND undone!=?",
            (undone, p["id"], undone),
        ).rowcount:
            if token:
                events.append(change_event(db, action, p["id"]))
        elif not db.one("SELECT 1 AS hit FROM lessons WHERE id=?", (p["id"],)):
            raise ValueError("Unknown observation")
    if action == "history":
        return (
            db.rows(
                "SELECT id,key,scope,rule,proof,explicit,created,undone FROM lessons ORDER BY id"
            ),
            events,
        )
    rows = db.rows(
        "SELECT id,key,rule,scope,explicit,proof,undone FROM lessons WHERE undone=0 ORDER BY id"
    )
    db.active_lessons = rows
    result = summarize(rows, p["here"], action)
    if action == "applied":
        result = only(result, p["key"])
    if token and action in ("list", "applied"):
        event = "retrieved" if action == "list" else "applied"
        events = [
            (event, row["key"], max(map(int, row["ids"].split(","))), True)
            for row in result
        ]
    return result, events


def summarize(rows, here, action):
    """Group observations the way `list` reports them."""
    groups = {}
    for r in sorted(rows, key=lambda r: r["id"]):
        if r["undone"] or r["scope"] not in ("global", here):
            continue
        g = groups.setdefault(
            (r["key"], r["scope"], r["rule"]),
            dict(
                key=r["key"],
                scope=r["scope"],
                rule=r["rule"],
                observations=0,
                explicit=0,
                ids=[],
                checks=[],
            ),
        )
        g["observations"] += 1
        g["explicit"] = max(g["explicit"], int(r["explicit"] or 0))
        g["ids"].append(str(r["id"]))
        if r["proof"] is not None and r["proof"] not in g["checks"]:
            g["checks"].append(r["proof"])
    threshold = config.preference_threshold()
    result = []
    for g in sorted(groups.values(), key=lambda g: (g["key"], g["scope"], g["rule"])):
        active = bool(
            g["explicit"] or (threshold is not None and g["observations"] >= threshold)
        )
        if action in ("list", "applied") and not active:
            continue
        result.append(
            dict(
                g,
                ids=",".join(g["ids"]),
                checks=",".join(g["checks"]) or None,
                active=active,
            )
        )
    return result


def only(result, key):
    result = [row for row in result if row["key"] == key]
    if len(result) != 1:
        raise ValueError("Expected exactly one active preference for this key")
    return result


def change_event(db, event, observation_id):
    # Snapshot whether this rule remains active, even after undoing one observation.
    a = db.one("SELECT key,scope,rule FROM lessons WHERE id=?", (observation_id,))
    rows = db.rows(
        "SELECT explicit FROM lessons WHERE scope=? AND key=? AND rule=? AND undone=0",
        (a["scope"], a["key"], a["rule"]),
    )
    threshold = config.preference_threshold()
    active = (threshold is not None and len(rows) >= threshold) or any(
        int(r["explicit"] or 0) for r in rows
    )
    return event, a["key"], observation_id, active


def lookup(key):
    """The active preference for KEY here, from the store or its snapshot."""
    try:
        db = store.connect()
        rows = db.rows(
            "SELECT id,key,rule,scope,explicit,proof,undone FROM lessons WHERE undone=0 ORDER BY id"
        )
    except store.Unavailable:
        rows = (store.load_snapshot() or {}).get("lessons")
        if rows is None:
            raise
    return only(summarize(rows, identity(), "list"), key)[0]


def offline(p, token, error):
    """Postgres is unreachable: read the snapshot, queue changes for replay."""
    action = p["action"]
    if action in ("list", "applied"):
        snapshot = store.load_snapshot()
        if snapshot is None:
            raise error
        result = summarize(snapshot["lessons"], p["here"], action)
        if action == "applied":
            result = only(result, p["key"])
        if token:
            event = "retrieved" if action == "list" else "applied"
            telemetry.log(
                [
                    (event, r["key"], max(map(int, r["ids"].split(","))), True)
                    for r in result
                ],
                token,
            )
        print(
            f"tinderbox: {error}. Using the preference snapshot from {snapshot['saved']} UTC.",
            file=sys.stderr,
        )
        return result
    if action in ("record", "undo", "restore"):
        if action == "record":
            for row in (store.load_snapshot() or {}).get("lessons", []):
                if (
                    row["key"] == p["key"]
                    and row["scope"] == p["scope"]
                    and row["rule"] != p["rule"]
                ):
                    raise ValueError(
                        "Reuse the exact existing rule for a repeat. Undo conflicting records first."
                    )
        entry = dict(type="lesson", params=p, thread=token)
        if token:
            entry["context"] = telemetry.context(token)
        if not store.enqueue(entry):
            raise error
        return dict(ok=True, queued=action, reason=str(error))
    raise error


def replay(db, entry):
    """Apply a queued change and its usage rows in one transaction.

    Called while the spool is locked, so it must not queue anything itself.
    """
    p, token = entry["params"], entry.get("thread")
    with db.transaction(lock=True):
        _, events = apply(db, p, token)
        if token and events:
            for row in telemetry.usage(events, token, entry.get("context")):
                db.insert("usage", row)


store.REPLAY["lesson"] = replay
