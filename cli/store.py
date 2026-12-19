"""Lessons and telemetry storage: local SQLite by default, Postgres when configured.

Both backends share one schema. SQL is written with `?` placeholders and only
features both engines support. Telemetry that cannot be written right away goes
to a private spool file and is replayed, in order, by the next command that
reaches the database.
"""

import hashlib
import json
import os
import sqlite3
import sys
import tempfile
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from common import CONFIG, SHARE, STATE, file_lock, is_windows

SQLITE = STATE / "lessons.db"
LEGACY_EVENTS = STATE / "thread-activity" / "events.db"
URL_FILE = CONFIG / "database.url"
BACKEND_FILE = CONFIG / "database.backend"
SPOOL = STATE / "spool.jsonl"
SPOOL_LOCK = STATE / "spool.lock"
REJECTED = STATE / "spool-rejected.jsonl"
SNAPSHOT = STATE / "lessons-snapshot.json"
DOWN = STATE / "database-down"
VENV = SHARE / "venv"
VENV_HINT = "~/.local/share/tinderbox/venv"
SCHEMA = 2
BACKOFF = 60
CONNECT_TIMEOUT = 2
LOCK_ID = 74_616_982
TABLES = ("lessons", "usage", "decisions")
VIEWS = ("usage_feed", "decisions_feed", "source_stats")
COLUMNS = {
    "lessons": (
        "id",
        "key",
        "rule",
        "scope",
        "task",
        "explicit",
        "proof",
        "created",
        "undone",
    ),
    "usage": (
        "id",
        "uid",
        "thread",
        "kind",
        "key",
        "event",
        "observation_id",
        "active",
        "project",
        "repo",
        "host",
        "client",
        "created",
    ),
    "decisions": (
        "id",
        "uid",
        "thread",
        "kind",
        "key",
        "observation_id",
        "action",
        "target",
        "from_value",
        "to_value",
        "note",
        "project",
        "repo",
        "branch",
        "host",
        "client",
        "created",
    ),
}

# Spool replay handlers by entry type, registered by the modules that own them.
REPLAY = {}


class Unavailable(OSError):
    """The configured database cannot be reached right now."""


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def private_dir(path):
    path = Path(path)
    if is_windows():
        path.mkdir(parents=True, exist_ok=True)
    else:
        path.mkdir(mode=0o700, parents=True, exist_ok=True)


def write_private(path, text):
    path = Path(path)
    private_dir(path.parent)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            if not is_windows():
                os.fchmod(out.fileno(), 0o600)
            out.write(text)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


# Configuration


def configured_url():
    try:
        return URL_FILE.read_text().strip() or None
    except FileNotFoundError:
        return None


def target():
    """Return the Postgres connection string in use, or None for SQLite."""
    env = os.environ.get("TINDERBOX_DATABASE_URL", "").strip()
    if env:
        return env
    try:
        if BACKEND_FILE.read_text().strip() != "postgres":
            return None
    except FileNotFoundError:
        return None
    return configured_url()


def backend():
    return "postgres" if target() else "sqlite"


_LIBPQ_SECRET_KEYS = frozenset({"password", "sslpassword"})


def _redact_libpq(conninfo):
    """Strip password and sslpassword entries following libpq conninfo quoting rules."""
    kept = []
    i = 0
    n = len(conninfo)
    while i < n:
        while i < n and conninfo[i].isspace():
            i += 1
        if i >= n:
            break
        start = i
        eq = conninfo.find("=", i)
        if eq == -1:
            kept.append(conninfo[i:].strip())
            break
        key = conninfo[i:eq].strip()
        if any(ch.isspace() for ch in key):
            end = i
            while end < n and not conninfo[end].isspace():
                end += 1
            kept.append(conninfo[i:end])
            i = end
            continue
        i = eq + 1
        while i < n and conninfo[i].isspace():
            i += 1
        is_secret = key.lower() in _LIBPQ_SECRET_KEYS
        closed = True
        if i < n and (conninfo[i] == "'" or (is_secret and conninfo[i] == '"')):
            quote = conninfo[i]
            closed = False
            i += 1
            while i < n:
                if conninfo[i] == "\\" and i + 1 < n:
                    i += 2
                elif conninfo[i] == quote:
                    i += 1
                    closed = True
                    break
                else:
                    i += 1
            if quote == '"':
                while i < n and not conninfo[i].isspace():
                    if conninfo[i] == "\\" and i + 1 < n:
                        i += 2
                    else:
                        i += 1
        else:
            while i < n and not conninfo[i].isspace():
                if conninfo[i] == "\\" and i + 1 < n:
                    i += 2
                else:
                    i += 1
        if not is_secret and closed:
            kept.append(conninfo[start:i].strip())
    return " ".join(kept)


def redact(url):
    """Show where a connection string points without its password or options."""
    if not url:
        return None
    if "://" in url:
        parts = urlsplit(url)
        host = parts.hostname or ""
        if parts.port:
            host += f":{parts.port}"
        if parts.username:
            host = f"{parts.username}@{host}"
        return urlunsplit((parts.scheme, host, parts.path, "", ""))
    return _redact_libpq(url)


def valid_url(url):
    return bool(url) and (
        url.startswith(("postgres://", "postgresql://"))
        or ("=" in url and "://" not in url)
    )


def psycopg():
    try:
        import psycopg as pg
    except ImportError:
        candidates = list(sorted(VENV.glob("lib/python3*/site-packages")))
        win_site = VENV / "Lib/site-packages"
        if win_site.is_dir():
            candidates.append(win_site)
        for site in candidates:
            if str(site) not in sys.path:
                sys.path.append(str(site))
        try:
            import psycopg as pg
        except ImportError:
            raise ValueError(
                "Postgres needs psycopg 3. Install it with: "
                f"python3 -m venv {VENV_HINT} && {VENV_HINT}/bin/pip install 'psycopg[binary]'"
            ) from None
    return pg


# Connections


class Store:
    def __init__(self, conn, kind):
        self.conn, self.kind = conn, kind

    def sql(self, query):
        return query.replace("?", "%s") if self.kind == "postgres" else query

    def run(self, query, params=()):
        return self.conn.execute(self.sql(query), tuple(params))

    def rows(self, query, params=()):
        cur = self.run(query, params)
        names = [d[0] for d in cur.description]
        return [dict(zip(names, row)) for row in cur.fetchall()]

    def one(self, query, params=()):
        rows = self.rows(query, params)
        return rows[0] if rows else None

    def busy(self, ms):
        if self.kind == "sqlite":
            self.conn.execute(f"PRAGMA busy_timeout={int(ms)}")

    @contextmanager
    def transaction(self, lock=False):
        if self.kind == "sqlite":
            self.conn.execute("BEGIN IMMEDIATE" if lock else "BEGIN")
            try:
                yield
                self.conn.execute("COMMIT")
            except BaseException:
                if self.conn.in_transaction:
                    self.conn.execute("ROLLBACK")
                raise
        else:
            with self.conn.transaction():
                if lock:
                    self.run("SELECT pg_advisory_xact_lock(?)", (LOCK_ID,))
                yield

    def transient(self, error):
        """Errors worth retrying later, as opposed to bad data."""
        if isinstance(error, Unavailable):
            return True
        if self.kind == "sqlite":
            return isinstance(error, sqlite3.OperationalError)
        pg = sys.modules.get("psycopg")
        return bool(pg) and isinstance(error, pg.OperationalError)

    def insert(self, table, row, ignore=True):
        cols = [c for c in row if c in COLUMNS[table]]
        if len(cols) != len(row):
            raise ValueError("Unknown column")
        query = f"INSERT INTO {table}({','.join(cols)}) VALUES ({','.join('?' * len(cols))})"
        if ignore:
            query += " ON CONFLICT DO NOTHING"
        return self.run(query, [row[c] for c in cols])

    def insert_many(self, table, rows, ignore=True):
        """Insert rows in as few round trips as the driver allows."""
        groups = {}
        for row in rows:
            cols = tuple(c for c in row if c in COLUMNS[table])
            if len(cols) != len(row):
                raise ValueError("Unknown column")
            groups.setdefault(cols, []).append([row[c] for c in cols])
        added = 0
        for cols, params in groups.items():
            query = f"INSERT INTO {table}({','.join(cols)}) VALUES ({','.join('?' * len(cols))})"
            if ignore:
                query += " ON CONFLICT DO NOTHING"
            if self.kind == "sqlite":
                cur = self.conn.executemany(query, params)
            else:
                # psycopg pipelines executemany: one round trip, not one per row.
                cur = self.conn.cursor()
                cur.executemany(self.sql(query), params)
            added += max(cur.rowcount, 0)
        return added

    def close(self):
        try:
            self.conn.close()
        except Exception:
            pass


_cache = {}


def recently_down():
    try:
        return time.time() - DOWN.stat().st_mtime < BACKOFF
    except FileNotFoundError:
        return False


def open_sqlite(path=SQLITE):
    private_dir(path.parent)
    conn = sqlite3.connect(path, timeout=10, isolation_level=None)
    store = Store(conn, "sqlite")
    store.busy(10_000)
    return store


def open_postgres(url, force=False):
    if not force and recently_down():
        raise Unavailable("Postgres was unreachable less than a minute ago")
    pg = psycopg()
    try:
        # search_path rides on the connection, saving a round trip per command.
        conn = pg.connect(
            url,
            connect_timeout=CONNECT_TIMEOUT,
            autocommit=True,
            options="-c search_path=tinderbox",
        )
    except pg.Error as error:
        try:
            private_dir(DOWN.parent)
            DOWN.touch()
        except OSError:
            pass
        reason = (str(error).strip().splitlines() or ["connection failed"])[-1]
        raise Unavailable(f"Postgres is unreachable: {reason}") from None
    DOWN.unlink(missing_ok=True)
    return Store(conn, "postgres")


def connect(flush_spool=True):
    """Open the configured store once per process, ready to use."""
    if "store" in _cache:
        return _cache["store"]
    url = target()
    store = open_postgres(url) if url else open_sqlite()
    try:
        ensure_schema(store)
    except BaseException:
        store.close()
        raise
    _cache["store"] = store
    if flush_spool:
        flush(store)
    return store


# Schema


def ddl(kind):
    sqlite = kind == "sqlite"
    pk = (
        "INTEGER PRIMARY KEY"
        if sqlite
        else "BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY"
    )
    ref = "INTEGER" if sqlite else "BIGINT"
    stamp = (
        "CURRENT_TIMESTAMP"
        if sqlite
        else "to_char(now() AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS')"
    )
    view = "CREATE VIEW IF NOT EXISTS" if sqlite else "CREATE OR REPLACE VIEW"
    return [
        f"""CREATE TABLE IF NOT EXISTS lessons (
            id {pk}, key TEXT, rule TEXT, scope TEXT, task TEXT,
            explicit INTEGER, proof TEXT, created TEXT DEFAULT {stamp},
            undone INTEGER DEFAULT 0, UNIQUE(scope,key,task))""",
        f"""CREATE TABLE IF NOT EXISTS usage (
            id {pk}, uid TEXT NOT NULL UNIQUE, thread TEXT NOT NULL,
            kind TEXT NOT NULL, key TEXT NOT NULL, event TEXT NOT NULL,
            observation_id {ref}, active INTEGER, project TEXT, repo TEXT,
            host TEXT, client TEXT, created TEXT NOT NULL)""",
        "CREATE INDEX IF NOT EXISTS usage_by_thread ON usage(thread,id)",
        """CREATE UNIQUE INDEX IF NOT EXISTS usage_once ON usage(thread,event,observation_id)
            WHERE event IN ('retrieved','applied')""",
        f"""CREATE TABLE IF NOT EXISTS decisions (
            id {pk}, uid TEXT NOT NULL UNIQUE, thread TEXT NOT NULL,
            kind TEXT NOT NULL, key TEXT NOT NULL, observation_id {ref},
            action TEXT NOT NULL, target TEXT NOT NULL, from_value TEXT,
            to_value TEXT, note TEXT, project TEXT, repo TEXT, branch TEXT,
            host TEXT, client TEXT, created TEXT NOT NULL)""",
        "CREATE INDEX IF NOT EXISTS decisions_by_thread ON decisions(thread,id)",
        f"""{view} usage_feed AS
            SELECT u.id, u.created, u.thread, u.project, u.repo, u.host, u.client,
                   u.kind, u.key, u.event, u.observation_id, u.active, l.rule, l.scope
            FROM usage u LEFT JOIN lessons l
            ON u.kind = 'preference' AND l.id = u.observation_id AND l.key = u.key""",
        f"""{view} decisions_feed AS
            SELECT d.id, d.created, d.thread, d.project, d.repo, d.branch, d.host,
                   d.client, d.kind, d.key, d.action, d.target, d.from_value,
                   d.to_value, d.note, l.rule, l.scope
            FROM decisions d LEFT JOIN lessons l
            ON d.kind = 'preference' AND l.id = d.observation_id AND l.key = d.key""",
        f"""{view} source_stats AS
            SELECT kind, key,
                   SUM(retrieved) AS retrieved, SUM(applied) AS applied,
                   SUM(invoked) AS invoked, SUM(reads) AS reads,
                   SUM(decided) AS decisions,
                   COUNT(DISTINCT thread) AS threads, MAX(created) AS last_used
            FROM (
                SELECT kind, key, thread, created,
                       CASE WHEN event = 'retrieved' THEN 1 ELSE 0 END AS retrieved,
                       CASE WHEN event = 'applied' THEN 1 ELSE 0 END AS applied,
                       CASE WHEN event = 'invoked' THEN 1 ELSE 0 END AS invoked,
                       CASE WHEN event = 'read' THEN 1 ELSE 0 END AS reads,
                       0 AS decided
                FROM usage WHERE event IN ('retrieved', 'applied', 'invoked', 'read')
                UNION ALL
                SELECT kind, key, thread, created, 0, 0, 0, 0, 1 FROM decisions
            ) activity GROUP BY kind, key""",
        f"""CREATE TABLE IF NOT EXISTS import_state (
            source TEXT PRIMARY KEY, last_rowid {ref} NOT NULL, updated TEXT)""",
        "CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL)",
    ]


def schema_version(store, fast=False):
    if fast and store.kind == "postgres":
        # One round trip when the schema is in place, the usual case. Only
        # outside a transaction: a failed query would abort it.
        pg = psycopg()
        try:
            row = store.one("SELECT max(version) AS version FROM tinderbox.schema_version")
            return (row or {}).get("version") or 0
        except (pg.errors.UndefinedTable, pg.errors.InvalidSchemaName):
            return 0
    if store.kind == "sqlite":
        exists = store.one(
            "SELECT 1 AS hit FROM sqlite_master WHERE type='table' AND name='schema_version'"
        )
    else:
        exists = store.one(
            "SELECT 1 AS hit WHERE to_regclass('tinderbox.schema_version') IS NOT NULL"
        )
    if not exists:
        return 0
    row = store.one("SELECT max(version) AS version FROM schema_version")
    return (row or {}).get("version") or 0


def ensure_schema(store):
    if schema_version(store, fast=True) >= SCHEMA and not (
        store.kind == "sqlite" and LEGACY_EVENTS.exists()
    ):
        return
    with store.transaction(lock=True):
        if store.kind == "postgres":
            store.run("CREATE SCHEMA IF NOT EXISTS tinderbox")
        if schema_version(store) < SCHEMA:
            # Views change shape between versions; tables only gain columns.
            for view in VIEWS:
                store.run(f"DROP VIEW IF EXISTS {view}")
            for statement in ddl(store.kind):
                store.run(statement)
            store.run("INSERT INTO schema_version(version) VALUES (?)", (SCHEMA,))
    if store.kind == "sqlite":
        adopt_legacy_events(store)


def adopt_legacy_events(store):
    """Move the earlier per-thread events database into the usage table once."""
    if not LEGACY_EVENTS.exists():
        return
    try:
        with sqlite3.connect(LEGACY_EVENTS.as_uri() + "?mode=ro", uri=True) as old:
            old.row_factory = sqlite3.Row
            rows = old.execute("SELECT * FROM events ORDER BY id").fetchall()
    except sqlite3.Error:
        return
    try:
        with store.transaction(lock=True):
            for r in rows:
                store.insert(
                    "usage",
                    dict(
                        uid=f"legacy-{r['id']}",
                        thread=r["thread"],
                        kind="preference",
                        key=r["key"],
                        event=r["event"],
                        observation_id=r["observation_id"],
                        active=int(r["active"]),
                        created=r["created"],
                    ),
                )
    except sqlite3.Error:
        return
    try:
        LEGACY_EVENTS.rename(LEGACY_EVENTS.with_name("events.db.migrated"))
    except FileNotFoundError:
        # Another process adopted it at the same time. Duplicates were ignored.
        pass


# Spool


@contextmanager
def spool_lock():
    private_dir(STATE)
    fd = os.open(SPOOL_LOCK, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        with file_lock(fd):
            yield
    finally:
        os.close(fd)


def enqueue(entry):
    """Append an entry for later replay. Returns False if even that failed."""
    try:
        with spool_lock():
            fd = os.open(SPOOL, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            with os.fdopen(fd, "a") as out:
                out.write(json.dumps(entry, sort_keys=True) + "\n")
        return True
    except OSError:
        return False


def spooled(path=SPOOL):
    try:
        return sum(1 for line in path.read_text().splitlines() if line.strip())
    except FileNotFoundError:
        return 0


def flush(store):
    try:
        if not SPOOL.exists() or SPOOL.stat().st_size == 0:
            return 0
    except OSError:
        return 0
    with spool_lock():
        lines = [line for line in SPOOL.read_text().splitlines() if line.strip()]
        done = 0
        store.busy(200)
        try:
            for line in lines:
                try:
                    entry = json.loads(line)
                    REPLAY[entry["type"]](store, entry)
                except Exception as error:
                    if store.transient(error):
                        break
                    reject(line, error)
                done += 1
                store.busy(200)
        finally:
            store.busy(10_000)
            rest = lines[done:]
            write_private(SPOOL, "".join(line + "\n" for line in rest))
    return done


def rejected_lessons():
    """Queued preference changes that could not be applied, for the user to see."""
    try:
        rows = [json.loads(line) for line in REJECTED.read_text().splitlines() if line]
    except (OSError, ValueError):
        return []
    found = []
    for row in rows:
        try:
            entry = json.loads(row["entry"])
        except (KeyError, TypeError, ValueError):
            continue
        if entry.get("type") == "lesson":
            p = entry.get("params", {})
            found.append(
                dict(
                    action=p.get("action"),
                    key=p.get("key"),
                    id=p.get("id"),
                    error=row.get("error"),
                    at=row.get("at"),
                )
            )
    return found


def clear_rejected():
    with spool_lock():
        write_private(REJECTED, "")


def reject(line, error):
    if '"type": "lesson"' in line:
        print(
            f"tinderbox: a queued preference change was rejected: {str(error)[:200]}. "
            "See tb db status.",
            file=sys.stderr,
        )
    try:
        fd = os.open(REJECTED, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(fd, "a") as out:
            out.write(
                json.dumps({"entry": line, "error": str(error)[:200], "at": now()})
                + "\n"
            )
    except OSError:
        pass


def write_rows(tables, store=None):
    """Write telemetry rows now, or spool them. Returns stored or queued."""
    entries = [
        {"type": "rows", "table": table, "row": row}
        for table, rows in tables.items()
        for row in rows
    ]
    if not entries:
        return "none"
    try:
        store = store or connect()
        store.busy(200)
        try:
            with store.transaction():
                for table, rows in tables.items():
                    store.insert_many(table, rows)
        finally:
            store.busy(10_000)
        return "stored"
    except Exception:
        # Telemetry never fails the command. Anything unwritable is replayed
        # later, and entries that still fail are kept in the rejected file.
        queued = all(enqueue(e) for e in entries)
        return "queued" if queued else "dropped"


def drop_spooled_rows():
    """Remove queued usage and decisions, keeping queued preference changes."""
    with spool_lock():
        try:
            lines = SPOOL.read_text().splitlines()
        except FileNotFoundError:
            return
        keep = []
        for line in lines:
            try:
                if json.loads(line).get("type") == "rows":
                    continue
            except ValueError:
                pass
            if line.strip():
                keep.append(line + "\n")
        write_private(SPOOL, "".join(keep))


def replay_rows(store, entry):
    if entry.get("table") not in ("usage", "decisions"):
        raise ValueError("Unknown spooled table")
    with store.transaction():
        store.insert(entry["table"], entry["row"])


REPLAY["rows"] = replay_rows


# Snapshot of lessons for when Postgres is unreachable


def save_snapshot(store, rows=None):
    """Keep the active lessons locally. Pass rows already read to skip a query."""
    if store.kind != "postgres":
        return
    try:
        if rows is None:
            rows = store.rows(
                "SELECT id,key,rule,scope,explicit,proof,undone FROM lessons WHERE undone=0 ORDER BY id"
            )
        write_private(SNAPSHOT, json.dumps({"saved": now(), "lessons": rows}))
    except (OSError, ValueError):
        pass


def load_snapshot():
    try:
        return json.loads(SNAPSHOT.read_text())
    except (OSError, ValueError):
        return None


# Copying between backends


def table_rows(store, table):
    cols = COLUMNS[table]
    return store.rows(f"SELECT {','.join(cols)} FROM {table} ORDER BY id")


def checksum(rows):
    h = hashlib.sha256()
    for row in rows:
        h.update(json.dumps(row, sort_keys=True, default=str).encode())
        h.update(b"\n")
    return h.hexdigest()


def normalize(rows):
    return [
        {k: (int(v) if isinstance(v, bool) else v) for k, v in row.items()}
        for row in rows
    ]
