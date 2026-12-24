import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "cli"))
import compare
import sharing


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.cwd = self.home / "first"
        self.cwd.mkdir()
        self.env = dict(os.environ, HOME=tmp.name, GIT_CONFIG_NOSYSTEM="1")
        self.env.pop("TB_FLARE_BRIDGE", None)
        for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
            self.env.pop(k, None)

    def cli(self, *args, ok=True):
        p = subprocess.run(
            [ROOT / "bin/tb", *args],
            capture_output=True,
            env=self.env,
            cwd=self.cwd,
            text=True,
        )
        self.assertEqual(p.returncode, 0 if ok else 1, p.stdout + p.stderr)
        return json.loads(p.stdout or p.stderr)

    def record(self, task, *flags):
        return self.cli(
            "learn", "record", "short", "Lead with the result", "--task", task, *flags
        )

    def test_independent_tasks_and_undo(self):
        self.record("a")
        self.record("a")
        self.assertEqual(self.cli("learn", "list"), [])
        self.cwd = self.home
        self.record("b")
        self.assertEqual(self.cli("learn", "list", "--full")[0]["observations"], 2)
        self.cli("learn", "undo", "1")
        self.assertFalse(self.cli("learn", "list"))
        self.cli("learn", "restore", "1")
        self.assertTrue(self.cli("learn", "list"))
        self.assertEqual(len(self.cli("learn", "history")), 2)
        self.assertFalse((self.home / ".agents").exists())

    def test_explicit_followup(self):
        self.record("a")
        self.record("a", "--explicit")
        self.assertEqual(self.cli("learn", "list", "--full")[0]["observations"], 1)

    def test_scoped_explicit(self):
        self.record("a", "--project", "--explicit")
        self.assertTrue(self.cli("learn", "list"))
        self.cwd = self.home
        self.assertFalse(self.cli("learn", "list"))

    def test_conflict_and_secret(self):
        self.record("a")
        for rule in ["Opposite", "Bearer hidden"]:
            self.cli("learn", "record", "short", rule, "--task", "b", ok=False)
        self.assertEqual(len(self.cli("learn", "history")), 1)

    def test_real_replay(self):
        p = self.cwd / ".tinderbox"
        p.mkdir()
        (p / "project.json").write_text(
            json.dumps({"resume": [[sys.executable, "check.py"]]})
        )
        (self.cwd / "check.py").write_text("assert open('upload').read() == 'complete'")
        file = self.cwd / "upload"
        file.write_text("partial")
        self.assertIn("resume", self.cli("verify", "--plan"))
        self.assertFalse(self.cli("verify", "resume", ok=False)["ok"])
        file.write_text("complete")
        self.assertEqual(
            len(self.cli("verify", "resume", "--repeat", "2")["checks"][0]["seconds"]),
            2,
        )

    def test_no_empty_pass(self):
        self.cli("verify", ok=False)
        plan = self.cli("verify", "--plan")
        self.assertEqual(plan["groups"], {})
        self.assertIn("repository's own", plan["note"])
        self.cli("evidence", "missing.png", ok=False)

    def test_check_mapping(self):
        self.cli("bind", "flare")
        self.assertIn("lint", self.cli("verify", "--plan"))
        self.assertFalse((self.cwd / ".tinderbox").exists())

    def node_repo(self, lock, scripts):
        subprocess.run(["git", "init", "-q", self.cwd], check=True, env=self.env)
        (self.cwd / lock).write_text("")
        (self.cwd / "package.json").write_text(json.dumps({"scripts": scripts}))

    def test_binding_outlives_its_profile(self):
        self.node_repo("yarn.lock", {"build": "true"})
        self.cli("bind", "flare")
        bindings = self.home / ".config/tinderbox/projects.json"
        bindings.write_text(bindings.read_text().replace("flare", "moved-away"))
        self.assertEqual(
            self.cli("verify", "--plan"), {"build": [["yarn", "run", "build"]]}
        )

    def checks(self, groups):
        folder = self.cwd / ".tinderbox"
        folder.mkdir(exist_ok=True)
        (folder / "project.json").write_text(json.dumps(groups))
        # A disposable home has no agents installed, so the overall status fails.
        return self.cli("doctor", ok=False)["project"]

    def test_doctor_names_stale_checks(self):
        self.node_repo("bun.lock", {"lint": "true"})
        stale = self.checks(
            {
                "lint": [["pnpm", "run", "lint"]],
                "gone": [["bun", "run", "typecheck"]],
                "files": [["bun", "x", "vitest", "run", "tests/old.test.ts"]],
            }
        )["stale"]
        self.assertEqual(len(stale), 3, stale)
        self.assertIn("uses pnpm, but this repository uses bun", stale[0])
        self.assertIn("no typecheck script", stale[1])
        self.assertIn("tests/old.test.ts no longer exists", stale[2])

    def test_doctor_accepts_current_checks(self):
        self.node_repo("bun.lock", {"lint": "true"})
        (self.cwd / "tests").mkdir()
        (self.cwd / "tests/now.test.ts").write_text("")
        report = self.checks(
            {
                "lint": [["bun", "run", "lint"]],
                "files": [["bunx", "vitest", "run", "tests/now.test.ts"]],
                "docs": [["npm", "run", "build", "--prefix", "docs/site"]],
                "other": [["python3", "-m", "unittest"]],
            }
        )
        self.assertEqual(report["stale"], [])
        self.assertIsNone(report["verify_skill"])
        skill = self.cwd / ".claude/skills/verify"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("---\nname: verify\n---\n")
        report = self.cli("doctor", ok=False)["project"]
        self.assertEqual(report["verify_skill"], ".claude/skills/verify/SKILL.md")

    def test_overlapping_rules_are_named(self):
        rules = self.home / ".claude/CLAUDE.md"
        rules.parent.mkdir()
        rules.write_text(
            "- Upload every screenshot and report to the gallery\n  by default.\n"
            "- Prefer small commits.\n"
        )
        rule = "Upload to the gallery only finished films. Keep each screenshot and report local."
        p = subprocess.run(
            [ROOT / "bin/tb", "learn", "record", "uploads", rule, "--task", "a", "--explicit"],
            capture_output=True, env=self.env, cwd=self.cwd, text=True, check=True,
        )
        self.assertIn("by default.", p.stderr)
        self.assertNotIn("small commits", p.stderr)
        self.assertEqual(json.loads(p.stdout)[0]["key"], "uploads")
        found = self.cli("learn", "overlaps")
        self.assertEqual([row["key"] for row in found], ["uploads"])
        self.assertEqual(found[0]["similar"][0]["source"], "instructions")
        rules.write_text("- Prefer small commits.\n")
        self.assertEqual(self.cli("learn", "overlaps"), [])

    def test_handoff(self):
        self.cli("handoff", "--next", "Replay", "--verified", "Sizes")
        self.assertEqual(self.cli("handoff")["next"], "Replay")

    @unittest.skipUnless(shutil.which("ffmpeg"), "requires ffmpeg")
    def test_media(self):
        def generate(name, w, h):
            subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    f"color=s={w}x{h}",
                    "-frames:v",
                    "1",
                    "-threads",
                    "1",
                    str(self.cwd / name),
                ],
                check=True,
            )

        generate("phone.png", 390, 844)
        generate("desktop.png", 1200, 800)
        self.cli("evidence", "--ui", "desktop.png", ok=False)
        self.cli("evidence", "--ui", "phone.png", "desktop.png")
        self.cli("evidence", "--video", "desktop.png", ok=False)
        (self.cwd / "broken.mp4").write_bytes(b"partial")
        self.cli("evidence", "--video", "broken.mp4", ok=False)

    def test_links_and_receipts(self):
        p = self.cwd / "clip,01.mp4"
        p.write_bytes(b"data")
        with (
            patch.object(sharing, "STATE", self.home),
            patch.object(sharing, "Client") as bridge,
            patch.object(sharing, "curl") as curl,
        ):
            mock = bridge.return_value.__enter__.return_value
            url = "https://example.org/media"
            ticket = {
                "upload_url": "https://example.org/transfer",
                "max_file_bytes": 10,
            }
            meta = {"file": {"size_bytes": 4, "url": url, "visibility": "private"}}
            mock.call.side_effect = [ticket, meta, meta]
            curl.return_value = json.dumps(
                {"data": {"id": "a", "pageUrl": url}}
            ).encode()
            self.assertTrue(sharing.share(p, "private")["verified"])
            self.assertEqual(sharing.share(p, "private")["url"], url)
            self.assertEqual(curl.call_count, 1)
            p.write_bytes(b"more")
            mock.call.side_effect = [ticket]
            curl.side_effect = ValueError("timeout")
            with self.assertRaises(ValueError):
                sharing.share(p, "private")
            with self.assertRaisesRegex(ValueError, "Unconfirmed"):
                sharing.share(p, "private")
            self.assertEqual(curl.call_count, 2)

    def test_invalid_public_evidence(self):
        client = Mock()
        for size, url, visibility in [
            (5, "https://example.org/video", "public"),
            (4, "https://example.org/?signed", "public"),
            (4, "https://example.org/video", "private"),
            (4, "https://example.org/video", "public"),
        ]:
            client.call.return_value = {
                "file": dict(size_bytes=size, url=url, visibility=visibility)
            }
            with (
                patch.object(sharing, "curl", return_value=b"404"),
                self.assertRaises(ValueError),
            ):
                sharing.verify(client, "a", 4, "public")

    def test_pr_revision(self):
        path = ROOT / "plugins/tinderbox/skills/pr-follow-through/scripts/pr-status.py"
        spec = importlib.util.spec_from_file_location("snapshot", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        rows = [{"commit_id": c, "body": "5/5"} for c in ["old", "new", None]]
        with (
            patch.object(sys, "argv", ["review", "--repo", "a/b", "--pr", "3"]),
            patch.object(
                module, "gh", side_effect=[{"headRefOid": "new"}, [rows], [[]], [[]]]
            ),
            patch("builtins.print") as out,
        ):
            module.main()
            result = json.loads(out.call_args.args[0])
            self.assertEqual(
                [x["is_current_head"] for x in result["reviews"]], [False, True, None]
            )

    def test_pr_open_items_and_wait(self):
        path = ROOT / "plugins/tinderbox/skills/pr-follow-through/scripts/pr-status.py"
        spec = importlib.util.spec_from_file_location("snapshot", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        bot = {"login": "somebot[bot]"}

        def pr(status, conclusion, mergeable="MERGEABLE"):
            return dict(headRefOid="new", state="OPEN", baseRefName="main", mergeable=mergeable,
                        statusCheckRollup=[dict(name="test", status=status, conclusion=conclusion)])

        def run(replies, *flags):
            with (
                patch.object(sys, "argv", ["review", "--repo", "a/b", "--pr", "3", *flags]),
                patch.object(module, "gh", side_effect=replies),
                patch.object(module.time, "sleep") as sleep,
                patch("builtins.print") as out,
            ):
                module.main()
            return json.loads(out.call_args.args[0]), sleep.call_count

        old = [{"user": bot, "commit_id": "old"}]
        new = [*old, {"user": bot, "commit_id": "new"}]
        inline = [{"user": bot, "commit_id": "new", "path": "a.js", "line": 1}] * 3
        threads = {"data": {"repository": {"pullRequest": {"reviewThreads": {"nodes": [{"isResolved": False}, {"isResolved": True}]}}}}}
        result, _ = run([pr("COMPLETED", "FAILURE", "CONFLICTING"), [old], [inline], [[]], threads])
        self.assertEqual(result["open_items"], [
            "conflicts with main", "failing checks: test",
            "current head not reviewed yet by somebot[bot]",
            "1 unresolved inline thread(s) to fix or answer",
        ])
        # Green checks are not enough while a bot that usually reviews hasn't.
        result, naps = run([
            pr("IN_PROGRESS", ""), [[]], [[]], [[]], [{"number": 2}], old,
            pr("COMPLETED", "SUCCESS"), [[]], [[]], [[]],
            pr("COMPLETED", "SUCCESS", "UNKNOWN"), [new], [[]], [[]],
            pr("COMPLETED", "SUCCESS"), [new], [[]], [[]],
        ], "--wait", "5")
        self.assertEqual((naps, result["open_items"], result["wait"]["settled"]), (3, [], True))
        noted = [{"user": bot, "commit_id": "new", "body": "Comments outside the diff (1)"}]
        result, _ = run([pr("COMPLETED", "SUCCESS"), [noted], [[]], [[]]])
        self.assertEqual(result["open_items"], ["comments outside the diff, in the review body by somebot[bot]"])
        # No bot history: finished checks are enough.
        result, naps = run([pr("COMPLETED", "SUCCESS"), [[]], [[]], [[]], []], "--wait", "5")
        self.assertEqual((naps, result["wait"]["settled"]), (0, True))

    def test_install_with_existing_user_layer(self):
        path = self.home / ".codex/AGENTS.md"
        path.parent.mkdir()
        path.write_text("keep my own rules\n")
        for _ in range(2):
            subprocess.run(
                [
                    ROOT / "scripts/install.sh",
                    "--cli",
                    "--skills",
                    "--router",
                    "--opencode",
                    "--antigravity",
                ],
                env=self.env,
                stdout=subprocess.DEVNULL,
                check=True,
            )
        self.assertEqual(path.read_text().count("keep my own rules"), 1)
        self.assertEqual(path.read_text().count("tinderbox:begin"), 1)
        for sub in [".claude", ".agents", ".config/opencode", ".gemini/config"]:
            self.assertTrue((self.home / sub / "skills/learn/SKILL.md").is_file())
        subprocess.run(
            [self.home / ".local/bin/tb", "learn", "list"],
            env=self.env,
            check=True,
            stdout=subprocess.DEVNULL,
        )

    def test_shared_mode_and_private_split(self):
        targets = [self.home / name for name in (
            ".claude/CLAUDE.md", ".codex/AGENTS.md", ".config/opencode/AGENTS.md",
            ".gemini/config/AGENTS.md")]
        installer = [ROOT / "scripts/install.sh", "--router", "--opencode", "--antigravity"]
        for mode in ("flint-mode", None):
            env = self.env.copy()
            env.pop("TINDERBOX_MODE", None)
            if mode:
                env["TINDERBOX_MODE"] = mode
            subprocess.run(installer, env=env, check=True, stdout=subprocess.DEVNULL)
        self.assertEqual(len({p.read_text() for p in targets}), 1)
        self.assertEqual(targets[0].read_text().count("<!-- tinderbox-mode:"), 1)
        self.assertIn("Start with the requested outcome", targets[0].read_text())
        targets[0].write_text(targets[0].read_text() + "personal rules\n")
        subprocess.run([sys.executable, ROOT / "scripts/router.py", "split", targets[0],
                        "--core", self.home / "core", "--personal", self.home / "personal"], check=True)
        self.assertEqual((self.home / "core").read_text(), (ROOT / "router/core.md").read_text())
        self.assertEqual((self.home / "personal").read_text(), "personal rules\n")
        targets[1].with_name("AGENTS.override.md").write_text("stale override")
        agents = self.cli("doctor", ok=False)["agents"]
        self.assertFalse(agents["codex"]["router"])
        self.assertEqual(agents["opencode"]["mode"], "flint-mode")
        subprocess.run(installer, env=dict(env, TINDERBOX_MODE=""), check=True, stdout=subprocess.DEVNULL)
        self.assertTrue(all("tinderbox-mode:" not in p.read_text() for p in targets))

    def test_read_bundled_skill(self):
        body = subprocess.check_output([ROOT / "bin/tb", "skill", "delivery"], env=self.env, text=True)
        self.assertIn("# How we work", body)
        self.cli("skill", "../learn", ok=False)

    def test_eval_is_paired(self):
        cases = json.loads((ROOT / "evals/decisions.json").read_text())
        a, k = compare.prompt("old", cases, 2)
        b, k2 = compare.prompt("new", cases, 2)
        self.assertEqual(k, k2)
        self.assertNotEqual(a, b)
        self.assertEqual(len(k), len(dict(k)))
        for row in json.loads((ROOT / "lessons/registry.json").read_text()):
            self.assertIn(row["scenario"], dict(k))
            self.assertTrue(
                any(
                    (folder / row["workflow"] / "SKILL.md").exists()
                    for folder in [ROOT / "skills", ROOT / "plugins/tinderbox/skills"]
                )
            )
