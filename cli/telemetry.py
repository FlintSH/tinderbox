"""Private telemetry: which preferences and skills were used, and what they changed.

Off unless the marker file exists and the agent runs in a T3 thread:
T3CODE_THREAD_ID, or an OPENCODE_SESSION_ID that T3's store maps to a thread.
Rows carry a digest of the thread ID, never the ID itself, and no prompt, task
text or command line.
"""

import hashlib
import json
import os
import re
import shlex
import socket
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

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


OPENCODE_SESSION = re.compile(r"ses_[A-Za-z0-9]{8,64}")
_thread = {}


def thread_id():
    """The T3 thread this agent runs in.

    T3 sets T3CODE_THREAD_ID for Claude Code, Codex and Antigravity. OpenCode
    runs one server for every thread, so its shell only has OPENCODE_SESSION_ID,
    which T3's store maps back to the thread.
    """
    if "id" not in _thread:
        value = os.environ.get("T3CODE_THREAD_ID", "").strip()
        session = os.environ.get("OPENCODE_SESSION_ID", "").strip()
        if not value and OPENCODE_SESSION.fullmatch(session):
            value = t3_thread_for_session(session) or ""
        _thread["id"] = value or None
    return _thread["id"]


def thread():
    try:
        value = thread_id()
        if value and MARKER.is_file():
            return hashlib.sha256(value.encode()).hexdigest()
    except (OSError, UnicodeError):
        return None


PROVIDERS = {"claudeagent": "claude", "claude": "claude", "codex": "codex",
             "opencode": "opencode", "antigravity": "antigravity"}


def provider(value):
    value = str(value or "").strip().lower()
    return PROVIDERS.get(value) or (value if re.fullmatch(r"[a-z0-9-]{1,24}", value) else None)


def t3_database():
    home = os.environ.get("T3CODE_HOME", "").strip()
    return Path(home or Path.home() / ".t3") / "userdata/statev2.sqlite"


def t3_open():
    path = t3_database()
    if not path.is_file():
        return None
    db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=2)
    db.row_factory = sqlite3.Row
    return db


def t3_thread_for_session(session):
    prefix = f"provider-turn:provider:opencode:native-turn:{session}"
    try:
        db = t3_open()
        if not db:
            return None
        try:
            row = db.execute(
                """SELECT thread_id FROM orchestration_v2_projection_turn_items
                   WHERE provider_turn_id = ? OR (provider_turn_id >= ? AND provider_turn_id < ?) LIMIT 1""",
                (prefix, prefix + "%3A", prefix + "%3B"),
            ).fetchone()
        finally:
            db.close()
    except sqlite3.Error:
        return None
    return row and row[0]


def t3_client():
    """The provider T3 runs this thread on: the source of truth when present."""
    value = thread_id()
    if not value:
        return None
    try:
        db = t3_open()
        if not db:
            return None
        with db:
            row = db.execute(
                """SELECT provider_instance_id, default_provider
                   FROM orchestration_v2_projection_threads WHERE thread_id=?""",
                (value,),
            ).fetchone()
        db.close()
    except sqlite3.Error:
        return None
    return row and (provider(row[0]) or provider(row[1]))


def client():
    override = os.environ.get("TB_CLIENT", "").strip().lower()
    if re.fullmatch(r"[a-z0-9-]{1,24}", override):
        return override
    found = t3_client()
    if found:
        return found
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


def repo(*where):
    """owner/name from the origin remote, else the checkout's folder name."""
    origin = git(*where, "remote", "get-url", "origin")
    match = re.search(r"[:/]([\w.-]+/[\w.-]+?)(?:\.git)?/?$", origin)
    if match:
        return match.group(1)
    top = git(*where, "rev-parse", "--show-toplevel")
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
    """Kept so older Claude Code hook configs stay quiet. Skills now come from T3."""
    return Raw("")


# Decisions


def clean(value, field):
    if value is None:
        return None
    value = value.strip()
    if not value:
        return None
    if UNSAFE.search(value):
        raise ValueError(
            f"Keep --{field} to one line without links, home paths or secrets"
        )
    if len(value) > TEXT_LIMIT:
        value = value[: TEXT_LIMIT - 1].rsplit(" ", 1)[0].rstrip(" ,.;:") + "…"
    return value


def label(text):
    """A short target from whatever wording the agent used, such as "PR body"."""
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-0123456789")
    if len(slug) > 24:
        slug = slug[:25].rsplit("-", 1)[0]
    return slug if TARGET.fullmatch(slug) else "work"


def decision(args, lookup):
    """Record what a preference or skill made the agent do differently."""
    match = SOURCE.fullmatch(args.source.strip().lower())
    if not match:
        raise ValueError("Name the source as preference:KEY or skill:NAME")
    kind, key = match.groups()
    action = next(a for a in ACTIONS if getattr(args, a) is not None)
    target = getattr(args, action).strip()
    before, after = clean(args.from_value, "from"), clean(args.to_value, "to")
    what, note = clean(args.what, "what"), clean(args.note, "note")
    if not TARGET.fullmatch(target):
        # `--chose "flat year tints"` names the result where a target belongs.
        if " " in target and not (what or before or after):
            what, target = clean(target, action), "work"
        else:
            target = label(target)
    if action == "declined" and note and not (what or before):
        what = "this rule"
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


# Skill usage from T3
#
# T3 keeps every tool call from every provider in one store, so one read-only
# pass covers Claude Code, Codex, OpenCode and Antigravity without a hook in
# each client. Rows get a stable uid, so importing twice changes nothing.

SKILL_TOOLS = ("skill", "use_skill")
READ_TOOLS = ("read", "read_file", "view", "view_file")
SKILL_FILE = re.compile(r"(?:^|/)skills/([a-z0-9][a-z0-9-]{0,63})/SKILL\.md$")
READ_COMMANDS = {"cat", "sed", "head", "tail", "less", "more", "bat", "nl", "awk"}


def command_skills(text):
    """Read simple shell commands without executing or scanning quoted examples."""
    if "skill" not in text or "<<" in text or len(text) > 65536:
        return
    source = text
    if re.match(r"^\s*(?:\S*/)?(?:bash|sh|zsh|fish)\s+-l?c\s+", text):
        try:
            wrapper = shlex.split(text)
        except ValueError:
            return
        if len(wrapper) != 3:
            return
        source = wrapper[2]
    lexer = shlex.shlex(source, posix=True, punctuation_chars=";&|\n")
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    try:
        words = list(lexer)
    except ValueError:
        return
    segment = []
    for word in words + [";"]:
        if not re.fullmatch(r"[;&|\n]+", word):
            segment.append(word)
            continue
        if not segment:
            continue
        command, *args = segment
        segment = []
        tool = command.rsplit("/", 1)[-1]
        if tool == "tb" and len(args) == 2 and args[0] == "skill":
            yield args[1]
        elif tool in READ_COMMANDS:
            for path in args:
                match = SKILL_FILE.search(path)
                if match:
                    yield match[1]


STALE_SECONDS = 24 * 3600
ITEMS = """
    SELECT i.rowid AS rid, i.turn_item_id, i.thread_id, i.type, i.status,
           i.payload_json, t.provider_instance_id, t.default_provider,
           p.workspace_root
    FROM orchestration_v2_projection_turn_items i
    LEFT JOIN orchestration_v2_projection_threads t ON t.thread_id = i.thread_id
    LEFT JOIN projection_projects p ON p.project_id = t.project_id
    WHERE i.rowid > ? AND i.rowid <= ?
      AND i.type IN ('dynamic_tool', 'command_execution')
      AND i.payload_json LIKE '%skill%'
    ORDER BY i.rowid"""


def stamp(value):
    """T3's ISO time as the store's UTC 'YYYY-MM-DD HH:MM:SS'."""
    try:
        when = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return when.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def age(value):
    try:
        when = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return (datetime.now(timezone.utc) - when).total_seconds()
    except ValueError:
        return float("inf")


def item_skills(kind, data, known):
    """(event, skill) pairs one T3 item shows, for tinderbox skills only."""
    found = []
    if data.get("outputIndicatesFailure"):
        return []
    if kind == "dynamic_tool":
        if isinstance(data.get("output"), dict) and data["output"].get("success") is False:
            return []
        tool = str(data.get("toolName") or "").lower()
        args = data.get("input") if isinstance(data.get("input"), dict) else {}
        if tool in SKILL_TOOLS:
            raw = args.get("skill") or args.get("name") or args.get("id")
            found.append(("invoked", str(raw or "").strip().lower().split(":")[-1]))
        elif tool in READ_TOOLS:
            for field in ("file_path", "path", "Path", "AbsolutePath", "filePath"):
                match = SKILL_FILE.search(str(args.get(field) or ""))
                if match:
                    found.append(("read", match.group(1)))
                    break
    elif kind == "command_execution" and isinstance(data.get("input"), str):
        if data.get("exitCode") not in (None, 0):
            return []
        found.extend(("read", name) for name in command_skills(data["input"]))
    seen, out = set(), []
    for pair in found:
        if pair[1] in known and pair not in seen:
            seen.add(pair)
            out.append(pair)
    return out


def item_client(item_id, thread_row):
    match = re.search(r"provider:([A-Za-z0-9-]+):native", item_id or "")
    return provider(match and match.group(1)) or provider(
        thread_row["provider_instance_id"]
    ) or provider(thread_row["default_provider"])


def place(root, cache):
    """(project, repo) for a T3 workspace root, as tb computes them inside it."""
    if not root:
        return None, None
    if root not in cache:
        where = ("-C", root)
        base = git(*where, "rev-parse", "--path-format=absolute", "--git-common-dir")
        top = git(*where, "rev-parse", "--show-toplevel") or root
        project = hashlib.sha256((base or top).encode()).hexdigest()[:20]
        cache[root] = (project, repo(*where) if base else None)
    return cache[root]


def t3_rows(start):
    """Usage rows for T3 items after rowid start, and the next safe cursor."""
    db = t3_open()
    if not db:
        return [], start
    try:
        top = db.execute(
            "SELECT max(rowid) FROM orchestration_v2_projection_turn_items"
        ).fetchone()[0] or 0
        if start > top:
            start = 0  # T3's store was reset: read it again, uids drop repeats
        items = db.execute(ITEMS, (start, top)).fetchall()
    finally:
        db.close()
    known, places, host = skill_names(), {}, socket.gethostname()[:64] or None
    rows, cursor = [], top
    for item in items:
        try:
            data = json.loads(item["payload_json"])
        except ValueError:
            continue
        if item["status"] in ("running", "idle"):
            if age(data.get("updatedAt")) < STALE_SECONDS:
                cursor = min(cursor, item["rid"] - 1)
            continue
        if item["status"] != "completed":
            continue
        pairs = item_skills(item["type"], data, known)
        if not pairs:
            continue
        project, name = place(item["workspace_root"], places)
        for event, skill in pairs:
            uid = hashlib.sha256(
                f"{item['turn_item_id']}\0{event}\0{skill}".encode()
            ).hexdigest()[:32]
            rows.append(
                dict(
                    uid="t3:" + uid,
                    thread=hashlib.sha256(item["thread_id"].encode()).hexdigest(),
                    project=project,
                    repo=name,
                    host=host,
                    client=item_client(item["turn_item_id"], item),
                    kind="skill",
                    key=skill,
                    event=event,
                    created=stamp(data.get("completedAt") or data.get("startedAt"))
                    or store.now(),
                )
            )
    return rows, max(cursor, start)


def import_t3(args=None, db=None):
    """Bring new skill usage over from T3. Quiet and harmless when there is none."""
    if not MARKER.is_file():
        return dict(status="off", imported=0)
    try:
        db = db or store.connect()
        row = db.one("SELECT last_rowid FROM import_state WHERE source='t3'")
        start = int(row["last_rowid"]) if row else 0
        rows, cursor = t3_rows(start)
        with db.transaction(lock=True):
            added = db.insert_many("usage", rows)
            db.run(
                """INSERT INTO import_state(source,last_rowid,updated) VALUES ('t3',?,?)
                   ON CONFLICT(source) DO UPDATE SET last_rowid=excluded.last_rowid,
                   updated=excluded.updated""",
                (cursor, store.now()),
            )
    except Exception as error:  # never break the read that triggered it
        return dict(status="unavailable", imported=0, error=str(error)[:200])
    return dict(status="stored", imported=added, scanned_to=cursor)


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
    import_t3(db=db)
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
