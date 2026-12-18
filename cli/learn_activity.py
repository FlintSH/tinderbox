"""Optional local thread events. Keep rule text in the lessons database."""

import hashlib
import os
import sqlite3
from contextlib import closing

from common import CONFIG, STATE

MARKER = CONFIG / "thread-activity.enabled"
DATABASE = STATE / "thread-activity" / "events.db"


def thread():
    value = os.environ.get("T3CODE_THREAD_ID", "").strip()
    try:
        if value and MARKER.is_file():
            return hashlib.sha256(value.encode()).hexdigest()
    except (OSError, UnicodeError):
        return None


def log(token, events):
    if not token or not events:
        return
    try:
        DATABASE.parent.mkdir(mode=0o700, exist_ok=True)
        with closing(sqlite3.connect(DATABASE, timeout=0)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY, thread TEXT NOT NULL, event TEXT NOT NULL,
                key TEXT NOT NULL, observation_id INTEGER NOT NULL, active INTEGER NOT NULL,
                created TEXT DEFAULT CURRENT_TIMESTAMP)""")
            db.execute("CREATE INDEX IF NOT EXISTS by_thread ON events(thread,id)")
            db.execute("""CREATE UNIQUE INDEX IF NOT EXISTS once_per_observation
                ON events(thread,event,observation_id) WHERE event IN ('retrieved','applied')""")
            db.executemany(
                """INSERT OR IGNORE INTO events(thread,event,key,observation_id,active)
                   VALUES (?,?,?,?,?)""",
                [(token, *event) for event in events],
            )
    except (OSError, sqlite3.Error, UnicodeError):
        # A busy or unavailable activity store must never fail a lesson command.
        return


def history():
    try:
        token = thread()
        if not token or not DATABASE.is_file():
            return []
        with closing(
            sqlite3.connect(DATABASE.as_uri() + "?mode=ro", uri=True, timeout=0)
        ) as db:
            db.row_factory = sqlite3.Row
            db.execute(
                "ATTACH DATABASE ? AS private",
                ((STATE / "lessons.db").as_uri() + "?mode=ro",),
            )
            return [
                dict(row, active=bool(row["active"]))
                for row in db.execute(
                    """SELECT e.event,e.key,l.rule,e.active,e.observation_id,l.scope,e.created
                       FROM events e JOIN private.lessons l
                       ON l.id=e.observation_id AND l.key=e.key
                       WHERE e.thread=? ORDER BY e.id""",
                    (token,),
                )
            ]
    except (OSError, sqlite3.Error, UnicodeError):
        return []
