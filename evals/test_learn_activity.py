import json
import os
import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path

TB = Path(__file__).resolve().parents[1] / "bin/tb"


class LearnActivity(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.cwd = self.home
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(HOME=tmp.name, T3CODE_THREAD_ID="thread-private")
        self.marker = self.home / ".config/tinderbox/thread-activity.enabled"
        self.marker.parent.mkdir(parents=True)
        self.marker.touch()
        self.db = self.home / ".local/state/tinderbox/thread-activity/events.db"

    def learn(self, *args, ok=True):
        p = subprocess.run(
            [TB, "learn", *args],
            check=False,
            env=self.env,
            cwd=self.cwd,
            capture_output=True,
            text=True,
        )
        self.assertEqual(p.returncode, 0 if ok else 1, p.stdout + p.stderr)
        if ok:
            self.assertEqual(p.stderr, "")
        return json.loads(p.stdout if ok else p.stderr)

    def record(self, *flags, task="private-task"):
        return self.learn(
            "record",
            "sample",
            "Private example",
            "--check",
            "private-proof",
            "--task",
            task,
            *flags,
        )

    def test_requires_both_and_respects_home(self):
        self.marker.unlink()
        expected = self.record("--explicit")
        self.assertEqual(self.learn("applied", "sample"), expected)
        self.assertEqual(self.learn("activity"), [])
        self.marker.touch()
        del self.env["T3CODE_THREAD_ID"]
        self.assertEqual(self.learn("list"), expected)
        self.env["T3CODE_THREAD_ID"] = " "
        self.assertEqual(self.learn("list"), expected)
        self.assertFalse(self.db.exists())
        self.env["T3CODE_THREAD_ID"] = "thread-private"
        self.assertEqual(self.learn("list"), expected)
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
            self.assertEqual(self.learn("list"), self.learn("applied", "sample"))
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
        for raw in (
            b"Private example",
            b"private-task",
            b"private-proof",
            b"thread-private",
            b"--explicit",
        ):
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

    def test_locked_store_is_best_effort(self):
        expected = self.record("--explicit")
        db = sqlite3.connect(self.db)
        self.addCleanup(db.close)
        db.execute("BEGIN EXCLUSIVE")
        self.assertEqual(self.learn("list"), expected)
        self.assertEqual(self.learn("activity"), [])
        self.learn("undo", "1")
        db.rollback()
        self.assertEqual(self.learn("list"), [])
        self.assertEqual(len(self.learn("activity")), 1)
