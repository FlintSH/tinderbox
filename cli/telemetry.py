"""Private telemetry: which preferences and skills were used, and what they changed.

Off unless the marker file exists and the agent runs in a thread with
T3CODE_THREAD_ID set. Rows carry a digest of the thread ID, never the ID
itself, and no prompt, task text or command line.
"""

import hashlib
import json
import os
import re
import socket
import sys
import uuid

import store
from common import CONFIG, ROOT, git, identity

MARKER = CONFIG / "thread-activity.enabled"
ACTIONS = ("changed", "added", "removed", "chose", "declined")
SOURCE = re.compile(r"(preference|skill):(?:tinderbox:)?([a-z0-9][a-z0-9-]{1,63})")
TARGET = re.compile(r"[a-z][a-z0-9-]{0,23}")
TEXT_LIMIT = 120
UNSAFE = re.compile(
    r"[\r\n]|Bearer |flr_|ghp_|github_pat_|\bsk-[a-zA-Z0-9_-]{12,}|://|/(?:home|Users)/|password\s*=",
    re.IGNORECASE,
)


class Raw(str):
    """Output printed as is instead of as JSON."""


def thread():
    value = os.environ.get("T3CODE_THREAD_ID", "").strip()
    try:
        if value and MARKER.is_file():
            return hashlib.sha256(value.encode()).hexdigest()
    except (OSError, UnicodeError):
        return None


def client():
    override = os.environ.get("TB_CLIENT", "").strip().lower()
    if re.fullmatch(r"[a-z0-9-]{1,24}", override):
        return override
    names = os.environ.keys()
    if os.environ.get("CLAUDECODE"):
        return "claude"
    for prefix, name in (
        ("CODEX_", "codex"),
        ("OPENCODE", "opencode"),
        ("ANTIGRAVITY", "antigravity"),
    ):
        if any(n.startswith(prefix) for n in names):
            return name
    return None


def repo():
    """owner/name from the origin remote, else the checkout's folder name."""
    origin = git("remote", "get-url", "origin")
    match = re.search(r"[:/]([\w.-]+/[\w.-]+?)(?:\.git)?/?$", origin)
    if match:
        return match.group(1)
    top = git("rev-parse", "--show-toplevel")
    return os.path.basename(top) if top else None


def context(token, branch=False):
    row = dict(
        uid=uuid.uuid4().hex,
        thread=token,
        project=identity(),
        repo=repo(),
        host=socket.gethostname()[:64] or None,
        client=client(),
        created=store.now(),
    )
    if branch:
        name = git("rev-parse", "--abbrev-ref", "HEAD")
        row["branch"] = name if name and name != "HEAD" else None
    return row


def usage(events, token, base=None):
    """Usage rows for lesson events: (event, key, observation_id, active)."""
    base = base or context(token)
    rows = []
    for event, key, observation, active in events:
        row = dict(base, uid=uuid.uuid4().hex)
        row.update(
            kind="preference",
            key=key,
            event=event,
            observation_id=observation,
            active=int(bool(active)),
        )
        rows.append(row)
    return rows


def log(events, token, store_=None, base=None):
    if not token or not events:
        return "off"
    return store.write_rows({"usage": usage(events, token, base)}, store_)


def activity():
    """This thread's preference events, in order. Empty when off or unreachable."""
    token = thread()
    if not token:
        return []
    try:
        db = store.connect()
        rows = db.rows(
            """SELECT event,key,rule,active,observation_id,scope,created FROM usage_feed
               WHERE thread=? AND kind='preference' AND rule IS NOT NULL ORDER BY id""",
            (token,),
        )
    except Exception:
        return []
    return [dict(r, active=bool(r["active"])) for r in rows]


# Skills


def skill_names():
    """Skills tinderbox installs: its own, its plugin's and pinned upstream ones."""
    names = {p.parent.name for p in ROOT.glob("skills/*/SKILL.md")}
    names |= {p.parent.name for p in ROOT.glob("plugins/*/skills/*/SKILL.md")}
    try:
        sources = json.loads((ROOT / "upstream/sources.json").read_text())
        for source in sources.get("skills", []):
            for entry in source.get("skills", []):
                names.add(entry if isinstance(entry, str) else entry.get("name"))
    except (OSError, ValueError, AttributeError):
        pass
    names.discard(None)
    return names


def skill_name(raw):
    name = str(raw or "").strip().lower().split(":")[-1]
    return name if name in skill_names() else None


def hook(args):
    """Record a Skill tool call from a Claude Code PostToolUse hook. Never fails."""
    try:
        token = thread()
        data = json.loads(sys.stdin.read() or "{}")
        if token and data.get("tool_name") == "Skill":
            name = skill_name((data.get("tool_input") or {}).get("skill"))
            if name:
                row = dict(context(token), kind="skill", key=name, event="invoked")
                store.write_rows({"usage": [row]})
    except Exception:
        pass
    return Raw("")


# Decisions


def clean(value, field):
    if value is None:
        return None
    value = value.strip()
    if not value:
        return None
    if len(value) > TEXT_LIMIT or UNSAFE.search(value):
        raise ValueError(
            f"Keep --{field} to one short line of up to {TEXT_LIMIT} characters, "
            "without links, home paths or secrets"
        )
    return value


def decision(args, lookup):
    """Record what a preference or skill made the agent do differently."""
    match = SOURCE.fullmatch(args.source.strip().lower())
    if not match:
        raise ValueError("Name the source as preference:KEY or skill:NAME")
    kind, key = match.groups()
    chosen = [(a, getattr(args, a)) for a in ACTIONS if getattr(args, a)]
    action, target = chosen[0]
    if not TARGET.fullmatch(target):
        raise ValueError("Use a short lowercase target such as ui, copy, commit or pr")
    before, after = clean(args.from_value, "from"), clean(args.to_value, "to")
    what, note = clean(args.what, "what"), clean(args.note, "note")
    if action == "changed":
        if what or not (before and after):
            raise ValueError("A change needs --from and --to")
    elif what:
        if action in ("removed", "declined"):
            if before:
                raise ValueError("Use --what or --from, not both")
            before = what
        else:
            if after:
                raise ValueError("Use --what or --to, not both")
            after = what
    if not (before or after):
        raise ValueError(f"Say what was {action} with --what")
    if action == "declined" and not note:
        raise ValueError("Say why it was declined with --note")

    rule = observation = None
    if kind == "preference":
        row = lookup(key)
        rule, observation = row["rule"], max(map(int, row["ids"].split(",")))
    elif key not in skill_names():
        raise ValueError(f"{key} is not a tinderbox skill")

    token = thread()
    base = context(token, branch=True)
    row = dict(
        base,
        kind=kind,
        key=key,
        observation_id=observation,
        action=action,
        target=target,
        from_value=before,
        to_value=after,
        note=note,
    )
    status = "off"
    if token:
        tables = {"decisions": [row]}
        if kind == "preference":
            applied = dict(base, uid=uuid.uuid4().hex)
            applied.pop("branch", None)
            applied.update(
                kind="preference",
                key=key,
                event="applied",
                observation_id=observation,
                active=1,
            )
            tables["usage"] = [applied]
        status = store.write_rows(tables)
    result = dict(
        source=f"{kind}:{key}",
        action=action,
        target=target,
        **{"from": before, "to": after},
        note=note,
        repo=row["repo"],
        branch=row["branch"],
        created=row["created"],
        status=status,
    )
    if rule:
        result["rule"] = rule
    return [result]


def decisions(args):
    token = thread()
    if not token:
        return []
    try:
        rows = store.connect().rows(
            """SELECT created,kind,key,action,target,from_value,to_value,note,repo,branch,rule
               FROM decisions_feed WHERE thread=? ORDER BY id""",
            (token,),
        )
    except Exception:
        return []
    return [
        {
            "source": f"{r['kind']}:{r['key']}",
            "action": r["action"],
            "target": r["target"],
            "from": r["from_value"],
            "to": r["to_value"],
            "note": r["note"],
            "repo": r["repo"],
            "branch": r["branch"],
            "created": r["created"],
            **({"rule": r["rule"]} if r["rule"] else {}),
        }
        for r in rows
    ]


# Export and erase


def export(args):
    views = {
        "usage": "usage_feed",
        "decisions": "decisions_feed",
        "stats": "source_stats",
    }
    chosen = list(views) if args.view == "all" else [args.view]
    if args.since and not re.fullmatch(
        r"\d{4}-\d{2}-\d{2}(?: \d{2}:\d{2}(?::\d{2})?)?", args.since
    ):
        raise ValueError("Use --since YYYY-MM-DD or 'YYYY-MM-DD HH:MM:SS' in UTC")
    db = store.connect()
    out = []
    for name in chosen:
        view = views[name]
        if name == "stats":
            query, params = f"SELECT * FROM {view} ORDER BY kind, key", ()
        elif args.since:
            query = f"SELECT * FROM {view} WHERE created >= ? ORDER BY id"
            params = (args.since,)
        else:
            query, params = f"SELECT * FROM {view} ORDER BY id", ()
        for row in db.rows(query, params):
            out.append(dict(view=name, **row))
    if args.format == "json":
        return out
    return Raw("".join(json.dumps(row, default=str) + "\n" for row in out))


def erase(args):
    db = store.connect()
    if args.all:
        if not args.yes:
            raise ValueError("Add --yes to erase all usage and decisions")
        where, params = "", ()
    elif args.thread:
        token = thread()
        if not token:
            raise ValueError("No thread to erase: telemetry is off here")
        where, params = " WHERE thread=?", (token,)
    else:
        where, params = " WHERE project=?", (identity(),)
    counts = {}
    with db.transaction(lock=True):
        for table in ("usage", "decisions"):
            counts[table] = db.run(f"DELETE FROM {table}{where}", params).rowcount
    if args.all:
        store.drop_spooled_rows()
    return dict(ok=True, erased=counts)
