import hashlib
import json
import os
import shlex
import sqlite3
import subprocess
import tempfile
import unittest
import uuid
from pathlib import Path

TB = Path(__file__).resolve().parents[1] / "bin/tb"
PG = os.environ.get("TB_TEST_POSTGRES_URL", "").strip()
PG_ADMIN = os.environ.get("TB_TEST_POSTGRES_ADMIN_URL", "").strip() or PG


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.cwd = self.home
        self.env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(("GIT_", "TINDERBOX_", "TB_", "CODEX_", "CLAUDE"))
        }
        self.env.update(
            HOME=tmp.name,
            T3CODE_THREAD_ID="thread-private",
            T3CODE_HOME=str(self.home / ".t3"),
        )
        self.marker = self.home / ".config/tinderbox/thread-activity.enabled"
        self.marker.parent.mkdir(parents=True)
        self.marker.touch()
        self.state = self.home / ".local/state/tinderbox"
        self.db = self.state / "lessons.db"

    def tb(self, *args, ok=True, stdin=None):
        p = subprocess.run(
            [TB, *args],
            check=False,
            env=self.env,
            cwd=self.cwd,
            capture_output=True,
            text=True,
            input=stdin,
        )
        self.assertEqual(p.returncode, 0 if ok else 1, p.stdout + p.stderr)
        self.stdout, self.stderr = p.stdout, p.stderr
        if args[:2] == ("telemetry", "export") and "json" not in args:
            return [json.loads(line) for line in p.stdout.splitlines()]
        if args[:2] == ("telemetry", "hook"):
            return p.stdout
        return json.loads(p.stdout if ok else p.stderr)

    def learn(self, *args, ok=True):
        result = self.tb("learn", *args, ok=ok)
        if ok:
            self.assertEqual(self.stderr, "")
        return result

    def record(self, *flags, task="private-task", key="sample"):
        return self.learn(
            "record",
            key,
            "Private example",
            "--check",
            "private-proof",
            "--task",
            task,
            *flags,
        )

    def usage(self):
        with sqlite3.connect(self.db) as db:
            return db.execute("SELECT kind,key,event FROM usage ORDER BY id").fetchall()


class LearnActivity(Base):
    def test_requires_both_and_respects_home(self):
        self.marker.unlink()
        expected = self.record("--explicit")
        self.assertEqual(self.learn("applied", "sample"), expected)
        self.assertEqual(self.learn("activity"), [])
        self.marker.touch()
        del self.env["T3CODE_THREAD_ID"]
        self.assertEqual(self.learn("list", "--full"), expected)
        self.env["T3CODE_THREAD_ID"] = " "
        self.assertEqual(self.learn("list", "--full"), expected)
        self.assertEqual(self.usage(), [])
        self.env["T3CODE_THREAD_ID"] = "thread-private"
        self.assertEqual(self.learn("list", "--full"), expected)
        self.assertEqual(len(self.learn("activity")), 1)
        self.marker.unlink()
        self.assertEqual(self.learn("activity"), [])
        self.env["HOME"] = str(self.home / "other")
        self.assertEqual(self.learn("list"), [])
        self.assertEqual(self.learn("activity"), [])

    def test_transitions_and_privacy(self):
        self.record()
        self.record()
        self.assertEqual(self.learn("list"), [])
        self.learn("applied", "sample", ok=False)
        self.record("--explicit")
        self.record("--explicit")
        self.record()
        self.learn("record", "sample", "Different", "--task", "x", ok=False)
        for _ in range(2):
            self.assertEqual(self.learn("list", "--full"), self.learn("applied", "sample"))
        for action in ("undo", "restore"):
            self.learn(action, "1")
            self.learn(action, "1")
        events = self.learn("activity")
        self.assertEqual(events, self.learn("activity"))
        self.assertEqual(
            [(r["event"], r["active"]) for r in events],
            [
                ("recorded", False),
                ("recorded", True),
                ("retrieved", True),
                ("applied", True),
                ("undo", False),
                ("restore", True),
            ],
        )
        for row in events:
            self.assertEqual(
                (row["key"], row["observation_id"], row["rule"]),
                ("sample", 1, "Private example"),
            )
        self.assertEqual(self.db.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.db.parent.stat().st_mode & 0o777, 0o700)
        for raw in (b"private-task", b"thread-private", b"--explicit"):
            self.assertNotIn(raw, self.db.read_bytes())

    def test_scope_and_thread(self):
        self.record("--project", "--explicit")
        self.record(task="two")
        self.record(task="three")
        self.learn("applied", "sample", ok=False)
        self.learn("applied", "missing", ok=False)
        self.assertEqual(len(self.learn("list")), 2)
        self.env["T3CODE_THREAD_ID"] = "other"
        self.assertEqual(self.learn("activity"), [])
        self.cwd = self.home / "elsewhere"
        self.cwd.mkdir()
        self.assertEqual(self.learn("applied", "sample")[0]["scope"], "global")
        self.assertEqual([r["observation_id"] for r in self.learn("activity")], [3])
        self.env["T3CODE_THREAD_ID"] = "thread-private"
        self.assertEqual(
            [r["event"] for r in self.learn("activity")],
            ["recorded"] * 3 + ["retrieved"] * 2,
        )

    def test_busy_store_spools_and_replays(self):
        expected = self.record("--explicit")
        db = sqlite3.connect(self.db, isolation_level=None)
        self.addCleanup(db.close)
        db.execute("BEGIN IMMEDIATE")
        self.assertEqual(self.learn("list", "--full"), expected)
        self.assertEqual(len(self.learn("activity")), 1)
        self.assertEqual(self.tb("db", "status")["spooled"], 1)
        db.execute("ROLLBACK")
        self.assertEqual(
            [r["event"] for r in self.learn("activity")], ["recorded", "retrieved"]
        )
        self.assertEqual((self.state / "spool.jsonl").read_text(), "")
        self.assertEqual((self.state / "spool.jsonl").stat().st_mode & 0o777, 0o600)

    def test_list_is_short_for_agents(self):
        self.record("--explicit")
        self.record("--explicit", key="second")
        rows = self.learn("list")
        self.assertEqual([set(r) for r in rows], [{"key", "scope", "rule", "active"}] * 2)
        # One rule per line, so `head` and `grep` cut between rules.
        self.assertEqual(len(self.stdout.splitlines()), len(rows) + 2)

    def test_list_matches_original_query(self):
        self.record("--explicit")
        self.record(task="b", key="second")
        self.record(task="c", key="second")
        self.record("--project", "--explicit", key="local")
        self.learn("undo", "2")
        with sqlite3.connect(self.db) as db:
            db.row_factory = sqlite3.Row
            original = [
                dict(r, active=bool(r["explicit"] or r["observations"] >= 2))
                for r in db.execute(
                    """SELECT key,scope,rule,count(*) as observations,max(explicit) as explicit,
                       group_concat(id) as ids,group_concat(distinct proof) as checks
                       FROM lessons WHERE undone=0 AND scope IN ('global','none')
                       GROUP BY key,scope,rule ORDER BY key"""
                )
            ]
        self.assertEqual(self.learn("history")[1]["undone"], 1)
        self.cwd = self.home / "elsewhere"
        self.cwd.mkdir()
        self.assertEqual(
            [r for r in self.learn("list", "--full") if r["key"] != "x"],
            [r for r in original if r["active"]],
        )

    def test_legacy_events_are_adopted_once(self):
        self.record("--explicit")
        legacy = self.state / "thread-activity/events.db"
        legacy.parent.mkdir()
        with sqlite3.connect(legacy) as old:
            old.execute(
                """CREATE TABLE events (id INTEGER PRIMARY KEY, thread TEXT, event TEXT,
                key TEXT, observation_id INTEGER, active INTEGER, created TEXT)"""
            )
            token = __import__("hashlib").sha256(b"thread-private").hexdigest()
            old.execute(
                "INSERT INTO events VALUES (1,?,'applied','sample',1,1,'2026-12-01 10:00:00')",
                (token,),
            )
        old.close()
        rows = self.learn("activity")
        self.assertEqual([r["event"] for r in rows], ["recorded", "applied"])
        self.assertEqual(rows[1]["created"], "2026-12-01 10:00:00")
        self.assertFalse(legacy.exists())
        self.assertTrue(legacy.with_name("events.db.migrated").exists())
        self.assertEqual(len(self.learn("activity")), len(rows))


class Decisions(Base):
    def test_preference_decision(self):
        self.record("--explicit", key="no-green")
        row = self.tb(
            "decision",
            "preference:no-green",
            "--changed",
            "ui",
            "--from",
            "green accent #22c55e",
            "--to",
            "teal #14b8a6",
            "--note",
            "primary button",
        )[0]
        self.assertEqual(
            (row["source"], row["action"], row["target"], row["from"], row["to"]),
            ("preference:no-green", "changed", "ui", "green accent #22c55e", "teal #14b8a6"),
        )
        self.assertEqual((row["rule"], row["status"]), ("Private example", "stored"))
        self.tb("decision", "preference:no-green", "--removed", "ui", "--what", "green badge")
        self.assertEqual(
            [r["event"] for r in self.learn("activity")], ["recorded", "applied"]
        )
        listed = self.tb("telemetry", "decisions")
        self.assertEqual(len(listed), 2)
        self.assertEqual(listed[1]["from"], "green badge")
        stats = self.tb("telemetry", "export", "--view", "stats")
        self.assertEqual(
            [(s["kind"], s["key"], s["applied"], s["decisions"], s["threads"]) for s in stats],
            [("preference", "no-green", 1, 2, 1)],
        )

    def test_skill_decision_and_hook(self):
        payload = {"tool_name": "Skill", "tool_input": {"skill": "visual-qa"}}
        self.assertEqual(self.tb("telemetry", "hook", stdin=json.dumps(payload)), "")
        self.assertFalse(self.db.exists())  # skills now come from T3 for every client
        row = self.tb(
            "decision", "skill:ui-content", "--removed", "copy", "--what", "hero tagline",
            "--note", "restated the heading",
        )[0]
        self.assertEqual((row["from"], row["to"], row["status"]), ("hero tagline", None, "stored"))
        self.tb("decision", "skill:not-a-skill", "--added", "check", "--what", "x", ok=False)
        feed = self.tb("telemetry", "export", "--view", "decisions")
        self.assertEqual(feed[0]["view"], "decisions")
        self.assertEqual(feed[0]["key"], "ui-content")
        self.assertIsNone(feed[0]["rule"])

    def test_validation(self):
        self.record("--explicit", key="no-green")
        bad = [
            ["preference:missing", "--added", "ui", "--what", "x"],
            ["green", "--added", "ui", "--what", "x"],
            ["preference:no-green", "--changed", "ui", "--from", "a"],
            ["preference:no-green", "--added", "ui"],
            ["preference:no-green", "--added"],
            ["preference:no-green", "--declined", "ui", "--what", "x"],
            ["preference:no-green", "--declined"],
            ["preference:no-green", "--added", "ui", "--what", "see https://example.com"],
            ["preference:no-green", "--added", "ui", "--what", "/" + "home/someone/file"],
            ["preference:no-green", "--added", "ui", "--what", "a", "--to", "b"],
        ]
        for args in bad:
            self.tb("decision", *args, ok=False)
        p = subprocess.run(
            [TB, "decision", "preference:no-green", "--added", "ui", "--removed", "ui"],
            env=self.env, cwd=self.cwd, capture_output=True,
        )
        self.assertEqual(p.returncode, 2)
        self.assertEqual(self.tb("telemetry", "decisions"), [])

    def test_plain_wording_is_accepted(self):
        """Calls agents really made, each of which used to fail and be retried."""
        self.record("--explicit", key="no-green")
        pref = "preference:no-green"
        row = self.tb("decision", pref, "--chose", "flat year tints and a range chart")[0]
        self.assertEqual((row["target"], row["to"]), ("work", "flat year tints and a range chart"))
        row = self.tb("decision", pref, "--declined", "--note", "the brief asked for green")[0]
        self.assertEqual((row["target"], row["from"], row["note"]), ("work", "this rule", "the brief asked for green"))
        row = self.tb("decision", pref, "--declined", "pr", "--note", "reviewers need a link")[0]
        self.assertEqual((row["target"], row["from"]), ("pr", "this rule"))
        row = self.tb("decision", pref, "--chose", "end card line", "--what", "the site's own title")[0]
        self.assertEqual((row["target"], row["to"]), ("end-card-line", "the site's own title"))
        row = self.tb("decision", pref, "--changed", "Shop sign placement on the front page", "--from", "a", "--to", "b")[0]
        self.assertRegex(row["target"], r"^[a-z][a-z0-9-]{0,23}$")
        row = self.tb("decision", pref, "--added", "report", "--what", "word " * 60)[0]
        self.assertLessEqual(len(row["to"]), 120)
        self.assertTrue(row["to"].endswith("word…"))
        # Shortening must never hide something the check would have refused.
        self.tb("decision", pref, "--added", "ui", "--what", "word " * 60 + "https://example.com", ok=False)

    def test_off_without_marker(self):
        self.record("--explicit", key="no-green")
        self.marker.unlink()
        row = self.tb("decision", "preference:no-green", "--chose", "ui", "--what", "teal")[0]
        self.assertEqual(row["status"], "off")
        self.marker.touch()
        self.assertEqual(self.tb("telemetry", "decisions"), [])

    def test_erase(self):
        self.record("--explicit", key="no-green")
        self.tb("decision", "preference:no-green", "--chose", "ui", "--what", "teal")
        self.env["T3CODE_THREAD_ID"] = "other"
        self.tb("decision", "preference:no-green", "--chose", "ui", "--what", "blue")
        self.assertEqual(self.tb("telemetry", "erase", "--thread")["erased"], {"usage": 1, "decisions": 1})
        self.env["T3CODE_THREAD_ID"] = "thread-private"
        self.assertEqual(len(self.tb("telemetry", "decisions")), 1)
        self.tb("telemetry", "erase", "--all", ok=False)
        self.tb("telemetry", "erase", "--all", "--yes")
        self.assertEqual(self.tb("telemetry", "export", "--view", "decisions"), [])
        self.assertEqual(len(self.learn("list")), 1)


class T3:
    """A minimal T3 store with the tables and payload shapes the importer reads."""

    def __init__(self, home):
        path = home / ".t3/userdata/statev2.sqlite"
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.executescript(
            """CREATE TABLE IF NOT EXISTS orchestration_v2_projection_turn_items (
                   turn_item_id TEXT PRIMARY KEY, thread_id TEXT, type TEXT,
                   status TEXT, payload_json TEXT, provider_turn_id TEXT);
               CREATE TABLE IF NOT EXISTS orchestration_v2_projection_threads (
                   thread_id TEXT PRIMARY KEY, project_id TEXT,
                   provider_instance_id TEXT, default_provider TEXT);
               CREATE TABLE IF NOT EXISTS projection_projects (
                   project_id TEXT PRIMARY KEY, workspace_root TEXT);"""
        )
        self.count = 0

    def thread(self, thread, provider, root=None):
        self.db.execute("INSERT OR REPLACE INTO projection_projects VALUES ('p-' || ?, ?)", (thread, root))
        self.db.execute(
            "INSERT OR REPLACE INTO orchestration_v2_projection_threads VALUES (?, 'p-' || ?, ?, ?)",
            (thread, thread, provider, provider),
        )
        self.db.commit()

    def item(self, tool, data, thread="thread-private", provider="claudeAgent", status="completed", kind="dynamic_tool", turn=None):
        self.count += 1
        item_id = f"turn-item:provider:{provider}:native-item:{self.count}"
        payload = dict(
            id=item_id, type=kind, status=status, toolName=tool, input=data,
            startedAt="2026-12-01T10:00:00.000Z", completedAt="2026-12-01T10:00:01.000Z",
            updatedAt="2099-01-01T00:00:00.000Z",
        )
        self.db.execute(
            "INSERT INTO orchestration_v2_projection_turn_items VALUES (?,?,?,?,?,?)",
            (item_id, thread, kind, status, json.dumps(payload), turn),
        )
        self.db.commit()
        return item_id

    def finish(self, item_id):
        self.db.execute(
            "UPDATE orchestration_v2_projection_turn_items SET status='completed' WHERE turn_item_id=?",
            (item_id,),
        )
        self.db.commit()


class Clients(Base):
    def skill_rows(self):
        with sqlite3.connect(self.db) as db:
            return db.execute(
                "SELECT client,key,event,created FROM usage WHERE kind='skill' ORDER BY client,key,event"
            ).fetchall()

    def test_imports_skill_use_from_every_provider(self):
        t3 = T3(self.home)
        for thread, name in (("c", "claudeAgent"), ("x", "codex"), ("o", "opencode"), ("a", "antigravity")):
            t3.thread(thread, name)
        t3.item("Skill", {"skill": "tinderbox:delivery"}, "c", "claudeAgent")
        t3.item("Read", {"file_path": "/x/skills/learn/SKILL.md"}, "c", "claudeAgent")
        t3.item(None, "/bin/bash -lc 'cat /x/skills/visual-qa/SKILL.md'", "x", "codex", kind="command_execution")
        t3.item("skill", {"id": "delivery"}, "o", "opencode")
        t3.item("read", {"path": "/x/skills/learn/SKILL.md"}, "o", "opencode")
        t3.item("Read", {"Path": "/x/skills/ui-content/SKILL.md"}, "a", "antigravity")
        # Not counted: unknown skills, other files, listing a skill, failed calls.
        t3.item("skill", {"id": "deep-research"}, "o", "opencode")
        t3.item("Read", {"file_path": "/x/skills/learn/README.md"}, "c", "claudeAgent")
        t3.item(None, "ls /x/skills/learn/SKILL.md", "x", "codex", kind="command_execution")
        t3.item("Skill", {"skill": "learn"}, "c", "claudeAgent", status="failed")
        pending = t3.item("Skill", {"skill": "council"}, "c", "claudeAgent", status="running")

        self.assertEqual(self.tb("telemetry", "import")["imported"], 6)
        expected = [
            ("antigravity", "ui-content", "read"),
            ("claude", "delivery", "invoked"),
            ("claude", "learn", "read"),
            ("codex", "visual-qa", "read"),
            ("opencode", "delivery", "invoked"),
            ("opencode", "learn", "read"),
        ]
        self.assertEqual([r[:3] for r in self.skill_rows()], expected)
        self.assertEqual({r[3] for r in self.skill_rows()}, {"2026-12-01 10:00:01"})

        # Idempotent, and an item still running is picked up once it finishes.
        self.assertEqual(self.tb("telemetry", "import")["imported"], 0)
        t3.finish(pending)
        self.assertEqual(self.tb("telemetry", "import")["imported"], 1)
        stats = {s["key"]: s for s in self.tb("telemetry", "export", "--view", "stats")}
        self.assertEqual((stats["learn"]["reads"], stats["delivery"]["invoked"]), (2, 2))
        self.assertEqual(stats["delivery"]["threads"], 2)

        # Off without the marker.
        self.marker.unlink()
        self.assertEqual(self.tb("telemetry", "import")["status"], "off")

    def test_bundled_cli_and_multiple_reads(self):
        t3 = T3(self.home)
        for provider in ("codex", "claudeAgent", "opencode", "antigravity"):
            t3.thread(provider, provider)
            t3.item(None, "tb skill delivery", provider, provider, kind="command_execution")
        for command in (
            "cat /skills/learn/SKILL.md /skills/ui-content/SKILL.md /skills/learn/SKILL.md; ls /skills/swarm/SKILL.md",
            "/bin/bash -lc 'tb skill visual-qa'",
            "/bin/bash -lc " + shlex.quote("printf 'ready'; cat /skills/render-qa/SKILL.md"),
            "echo tb skill swarm",
            "echo 'cat /skills/swarm/SKILL.md'",
            "HOME=/tmp/test tb skill swarm",
            "cat /skills/swarm/SKILL.md.bak",
        ):
            t3.item(None, command, "codex", "codex", kind="command_execution")
        self.assertEqual(self.tb("telemetry", "import")["imported"], 8)
        self.assertEqual(sorted(r[1] for r in self.skill_rows()),
                         ["delivery"] * 4 + ["learn", "render-qa", "ui-content", "visual-qa"])
        self.assertEqual(self.tb("telemetry", "import")["imported"], 0)

    def test_client_comes_from_t3(self):
        self.record("--explicit", key="no-green")
        T3(self.home).thread("thread-private", "opencode")
        self.env["CLAUDECODE"] = "1"  # T3's record wins over the environment
        self.tb("decision", "preference:no-green", "--chose", "ui", "--what", "teal")
        feed = self.tb("telemetry", "export", "--view", "decisions")
        self.assertEqual(feed[0]["client"], "opencode")

    def test_opencode_thread_comes_from_its_session(self):
        # OpenCode serves every thread from one process, so T3 can't set
        # T3CODE_THREAD_ID there. Its session ID leads to the thread instead.
        self.record("--explicit", key="no-green")
        t3 = T3(self.home)
        t3.thread("thread-oc", "opencode")
        t3.item("bash", {}, "thread-oc", "opencode", turn="provider-turn:provider:opencode:native-turn:ses_abcdef123456%3Aattempt%3A1")
        del self.env["T3CODE_THREAD_ID"]
        self.env["OPENCODE_SESSION_ID"] = "ses_abcdef12"
        self.assertEqual(self.tb("decision", "preference:no-green", "--chose", "ui", "--what", "teal")[0]["status"], "off")
        self.env["OPENCODE_SESSION_ID"] = "ses_abcdef123456"
        self.assertEqual(self.tb("decision", "preference:no-green", "--chose", "ui", "--what", "teal")[0]["status"], "stored")
        feed = self.tb("telemetry", "decisions")
        self.assertEqual(len(feed), 1)
        rows = self.tb("telemetry", "export", "--view", "decisions")
        self.assertEqual(rows[0]["client"], "opencode")
        self.assertEqual(rows[0]["thread"], hashlib.sha256(b"thread-oc").hexdigest())

    def test_upgrades_schema_one(self):
        self.record("--explicit", key="no-green")
        with sqlite3.connect(self.db) as db:
            db.executescript(
                """DROP VIEW source_stats; DROP TABLE import_state; DELETE FROM schema_version;
                   INSERT INTO schema_version VALUES (1);
                   CREATE VIEW source_stats AS SELECT kind, key FROM usage;"""
            )
        self.learn("applied", "no-green")
        stats = self.tb("telemetry", "export", "--view", "stats")
        self.assertEqual((stats[0]["applied"], stats[0]["reads"]), (1, 0))
        with sqlite3.connect(self.db) as db:
            self.assertEqual(db.execute("SELECT max(version) FROM schema_version").fetchone()[0], 2)


@unittest.skipUnless(PG, "set TB_TEST_POSTGRES_URL to a disposable database")
class Postgres(Base):
    def setUp(self):
        super().setUp()
        self.pg_env()

    def pg_env(self):
        import psycopg

        self.schema = "tinderbox"
        with psycopg.connect(PG, autocommit=True) as conn:
            conn.execute("DROP SCHEMA IF EXISTS tinderbox CASCADE")
        self.addCleanup(self.drop)

    def drop(self):
        import psycopg

        with psycopg.connect(PG, autocommit=True) as conn:
            conn.execute("DROP SCHEMA IF EXISTS tinderbox CASCADE")

    def test_set_requires_stdin_and_switches_when_local_is_empty(self):
        self.tb("db", "set", "postgres", stdin="nonsense\n", ok=False)
        result = self.tb("db", "set", "postgres", stdin=PG + "\n")
        self.assertEqual(result["backend"], "postgres")
        self.assertNotIn("password", json.dumps(result).lower())
        url = self.home / ".config/tinderbox/database.url"
        self.assertEqual(url.stat().st_mode & 0o777, 0o600)
        self.record("--explicit", key="no-green")
        self.tb("decision", "preference:no-green", "--chose", "ui", "--what", "teal")
        status = self.tb("db", "status")
        self.assertEqual((status["backend"], status["reachable"]), ("postgres", True))
        self.assertEqual(status["rows"], {"lessons": 1, "usage": 2, "decisions": 1})
        self.assertFalse(self.db.exists())

    def test_migrate_round_trip_and_offline(self):
        self.record("--explicit", key="no-green")
        self.record(key="other", task="a")
        self.record(key="other", task="b")
        self.learn("list")
        self.tb("decision", "preference:no-green", "--changed", "ui", "--from", "green", "--to", "teal")
        T3(self.home).item("Skill", {"skill": "delivery"})
        self.tb("telemetry", "import")
        before = self.learn("list"), self.learn("activity"), self.tb("telemetry", "decisions")
        result = self.tb("db", "set", "postgres", stdin=PG + "\n")
        self.assertEqual(result["backend"], "sqlite")
        self.assertIn("migrate", result["next"])
        plan = self.tb("db", "migrate", "--to", "postgres", "--dry-run")
        self.assertEqual(plan["rows"]["lessons"], 3)
        self.assertTrue(self.db.exists())
        moved = self.tb("db", "migrate", "--to", "postgres")
        self.assertEqual(moved["rows"], {"lessons": 3, "usage": 7, "decisions": 1})
        self.assertFalse(self.db.exists())
        self.assertEqual(self.tb("db", "status")["backend"], "postgres")
        import psycopg

        with psycopg.connect(PG, autocommit=True) as conn:
            cursor = conn.execute(
                "SELECT last_rowid FROM tinderbox.import_state WHERE source='t3'"
            ).fetchone()
        self.assertEqual(cursor, (1,))  # the T3 import resumes, not restarts
        self.assertEqual((self.learn("list"), self.learn("activity"), self.tb("telemetry", "decisions")), before)
        self.record("--explicit", key="fresh", task="c")
        self.assertEqual(self.learn("history")[-1]["id"], 4)

        # Unreachable: reads come from the snapshot, writes queue and replay in order.
        good = (self.home / ".config/tinderbox/database.url").read_text()
        self.env["TINDERBOX_DATABASE_URL"] = "postgresql://nobody@127.0.0.1:9/none"
        listed = self.tb("learn", "list")
        self.assertIn("snapshot", self.stderr)
        self.assertEqual([r["key"] for r in listed], ["fresh", "no-green", "other"])
        queued = self.tb("learn", "undo", "4")
        self.assertEqual(queued["queued"], "undo")
        self.assertEqual(
            self.tb("decision", "preference:no-green", "--added", "ui", "--what", "teal toggle")[0]["status"],
            "queued",
        )
        self.tb("learn", "history", ok=False)
        self.tb("learn", "record", "other", "Changed rule", "--task", "d", ok=False)
        self.assertEqual(self.tb("learn", "undo", "99")["queued"], "undo")
        del self.env["TINDERBOX_DATABASE_URL"]
        self.assertEqual(good, (self.home / ".config/tinderbox/database.url").read_text())
        (self.state / "database-down").unlink()
        listed = self.tb("learn", "list")
        self.assertIn("rejected", self.stderr)
        self.assertEqual([r["key"] for r in listed], ["no-green", "other"])
        self.tb("learn", "list")
        self.assertIn("could not be applied", self.stderr)
        self.assertEqual(len(self.tb("telemetry", "decisions")), 2)
        status = self.tb("db", "status")
        self.assertEqual(status["spooled"], 0)
        self.assertEqual(
            [(r["action"], r["id"]) for r in status["rejected_lessons"]], [("undo", 99)]
        )
        self.assertEqual(self.tb("db", "status", "--clear-rejected")["cleared"], 1)
        self.learn("list")

        back = self.tb("db", "migrate", "--to", "sqlite")
        self.assertEqual(back["target"], "sqlite")
        self.assertEqual([r["key"] for r in self.learn("list")], ["no-green", "other"])
        self.assertEqual(len(self.tb("telemetry", "decisions")), 2)
        self.tb("db", "migrate", "--to", "sqlite", ok=False)

    def test_reader_sees_only_views(self):
        import psycopg

        self.tb("db", "set", "postgres", stdin=PG + "\n")
        self.record("--explicit", key="no-green")
        self.tb("decision", "preference:no-green", "--chose", "ui", "--what", "teal")
        role = "tb_reader_" + uuid.uuid4().hex[:8]
        with psycopg.connect(PG_ADMIN, autocommit=True) as conn:
            conn.execute(f"CREATE ROLE {role} LOGIN PASSWORD 'r'")
        self.addCleanup(self.drop_role, role)
        self.tb("db", "grant-reader", "missing_role_x", ok=False)
        self.assertEqual(self.tb("db", "grant-reader", role)["role"], role)
        reader = psycopg.conninfo.make_conninfo(PG, user=role, password="r")
        with psycopg.connect(reader) as conn:
            rows = conn.execute("SELECT key, to_value FROM tinderbox.decisions_feed").fetchall()
            self.assertEqual(rows, [("no-green", "teal")])
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                conn.execute("SELECT * FROM tinderbox.lessons")

    def drop_role(self, role):
        import psycopg

        with psycopg.connect(PG_ADMIN, autocommit=True) as conn:
            conn.execute(f"REVOKE ALL ON ALL TABLES IN SCHEMA tinderbox FROM {role}")
            conn.execute(f"DROP OWNED BY {role}")
            conn.execute(f"DROP ROLE IF EXISTS {role}")
