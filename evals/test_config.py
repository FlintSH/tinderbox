import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path, PureWindowsPath
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "cli"))
import common
import config
import router_gen
import sharing
import startup
import store


class CommonCrossPlatform(unittest.TestCase):
    def test_platform_helpers(self):
        with patch.object(common, "is_windows", return_value=True):
            self.assertEqual(common.platform_name(), "windows")
        with (
            patch.object(common, "is_windows", return_value=False),
            patch.object(common.sys, "platform", "darwin"),
        ):
            self.assertEqual(common.platform_name(), "macos")
        with (
            patch.object(common, "is_windows", return_value=False),
            patch.object(common.sys, "platform", "linux"),
        ):
            self.assertEqual(common.platform_name(), "linux")

    def test_save_and_file_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "sub" / "data.json"
            common.save(target, {"ok": True})
            self.assertEqual(json.loads(target.read_text(encoding="utf-8")), {"ok": True})
            if not common.is_windows():
                self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)
                self.assertEqual(stat.S_IMODE(target.parent.stat().st_mode), 0o700)

            lock_path = Path(tmp) / "test.lock"
            with lock_path.open("a+") as f:
                with common.file_lock(f.fileno()):
                    f.write("locked\n")
            self.assertEqual(lock_path.read_text(encoding="utf-8"), "locked\n")

    def test_sharing_readline_timeout_windows_path(self):
        with patch.object(sharing, "is_windows", return_value=True):
            stream = io.StringIO('{"id": 1, "result": {}}\n')
            self.assertEqual(
                sharing._readline_timeout(stream, timeout=1),
                '{"id": 1, "result": {}}\n',
            )

            class SlowStream:
                def readline(self):
                    import time

                    time.sleep(0.5)
                    return ""

            with self.assertRaisesRegex(ValueError, "MCP timeout"):
                sharing._readline_timeout(SlowStream(), timeout=0.05)

    def test_store_write_private_and_psycopg_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "secret.txt"
            store.write_private(p, "hello\n")
            self.assertEqual(p.read_text(encoding="utf-8"), "hello\n")
            if not common.is_windows():
                self.assertEqual(stat.S_IMODE(p.stat().st_mode), 0o600)


class ConfigModule(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.cfg_dir = self.home / ".config/tinderbox"
        self.cfg_file = self.cfg_dir / "config.json"

    def test_defaults_and_missing_file_not_created(self):
        cfg = config.load(self.cfg_file)
        self.assertFalse(self.cfg_file.exists())
        self.assertEqual(cfg["version"], 1)
        self.assertFalse(cfg["configured"])
        self.assertEqual(cfg["harnesses"], [])
        self.assertEqual(cfg["preferences"]["activation"], "two-tasks")
        self.assertEqual(cfg["preferences"]["default_scope"], "global")
        self.assertEqual(cfg["preferences"]["storage"], "sqlite")
        self.assertEqual(cfg["theme"], "fl1nt")
        self.assertTrue(all(cfg["defaults"].values()))
        self.assertEqual(len(cfg["defaults"]), len(config.DEFAULTS_CATALOG))
        self.assertEqual(config.preference_threshold(cfg), 2)
        self.assertEqual(config.default_scope(cfg), "global")
        self.assertEqual(config.configured_harnesses(cfg), [])
        self.assertTrue(config.is_default_router(cfg))

    def test_save_load_reset_and_validation(self):
        saved = config.save_config(
            {
                "harnesses": ["claude", "codex", "claude"],
                "preferences": {
                    "activation": "one-task",
                    "default_scope": "project",
                    "storage": "sqlite",
                },
                "defaults": {"swarm": False, "worktrees": False},
                "packs": {"upstream_skills": False},
                "mode": "sample-mode",
                "t3_activity": True,
            },
            path=self.cfg_file,
        )
        self.assertTrue(self.cfg_file.is_file())
        if not common.is_windows():
            self.assertEqual(stat.S_IMODE(self.cfg_file.stat().st_mode), 0o600)
        self.assertTrue(saved["configured"])
        self.assertEqual(saved["harnesses"], ["claude", "codex"])
        self.assertEqual(config.configured_harnesses(saved), ["claude", "codex"])
        self.assertEqual(config.preference_threshold(saved), 1)
        self.assertEqual(config.default_scope(saved), "project")
        self.assertFalse(config.is_default_router(saved))

        loaded = config.load(self.cfg_file)
        self.assertEqual(loaded, saved)
        self.assertFalse(loaded["defaults"]["swarm"])
        self.assertTrue(loaded["defaults"]["deliver"])

        with self.assertRaises(ValueError):
            config.save_config({"harnesses": ["unknown"]}, path=self.cfg_file)
        with self.assertRaises(ValueError):
            config.save_config(
                {"preferences": {"activation": "never"}}, path=self.cfg_file
            )
        with self.assertRaises(ValueError):
            config.save_config(
                {"defaults": {"deliver": "yes"}}, path=self.cfg_file
            )

        reset_cfg = config.reset(self.cfg_file)
        self.assertFalse(self.cfg_file.exists())
        self.assertEqual(reset_cfg, config.default_config())

    def test_detect_harnesses_in_temp_home(self):
        (self.home / ".claude").mkdir()
        (self.home / ".config/opencode").mkdir(parents=True)
        with patch.object(
            config.shutil, "which", side_effect=lambda exe: "/bin/codex" if exe == "codex" else None
        ):
            found = config.detect_harnesses(self.home)
        self.assertEqual(
            list(found.keys()), ["claude", "codex", "opencode", "antigravity"]
        )
        self.assertEqual(
            (found["claude"]["cli"], found["claude"]["dir_exists"], found["claude"]["detected"]),
            (False, True, True),
        )
        self.assertEqual(
            (found["codex"]["cli"], found["codex"]["dir_exists"], found["codex"]["detected"]),
            (True, False, True),
        )
        self.assertEqual(
            (found["opencode"]["cli"], found["opencode"]["dir_exists"], found["opencode"]["detected"]),
            (False, True, True),
        )
        self.assertEqual(
            (
                found["antigravity"]["cli"],
                found["antigravity"]["dir_exists"],
                found["antigravity"]["detected"],
            ),
            (False, False, False),
        )
        self.assertTrue(found["claude"]["rules_path"].endswith("CLAUDE.md"))
        self.assertTrue(found["codex"]["skills_path"].endswith("skills"))

    def test_dynamic_common_config_monkeypatch(self):
        with patch.object(common, "CONFIG", self.cfg_dir):
            self.assertEqual(config.preference_threshold(), 2)
            config.save_config({"preferences": {"activation": "explicit-only"}})
            self.assertIsNone(config.preference_threshold())


class RouterGen(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)

    def test_render_core_verbatim_on_defaults(self):
        expected = (ROOT / "router/core.md").read_text(encoding="utf-8")
        self.assertEqual(router_gen.render_core(None), expected)
        self.assertEqual(router_gen.render_core(config.default_config()), expected)

    def test_customized_block_keeps_the_stock_wording(self):
        cfg = config.default_config()
        cfg["defaults"]["swarm"] = False

        def bullets(text):
            return {" ".join(b.split()) for b in text.split("<!-- tinderbox:end")[0].split("\n- ")[1:]}

        stock = bullets(router_gen.render_core(None))
        self.assertEqual(
            {b.split(":")[0][:40] for b in stock - bullets(router_gen.render_core(cfg))},
            {"Use `swarm` when the user asks for maximum"[:40], "On a correction, fix the immediate issue"},
        )

    def test_render_core_customized(self):
        cfg = config.default_config()
        cfg["preferences"]["activation"] = "explicit-only"
        cfg["preferences"]["default_scope"] = "project"
        cfg["defaults"]["swarm"] = False
        cfg["defaults"]["worktrees"] = False

        rendered = router_gen.render_core(cfg)
        self.assertIn("Managed by tinderbox (tb setup)", rendered)
        self.assertTrue(rendered.endswith("<!-- tinderbox:end -->\n"))
        self.assertIn("explicitly marked lasting (--explicit)", rendered)
        self.assertIn("Default preference scope is project", rendered)
        self.assertIn("Deliver the whole ask", rendered)
        self.assertIn("Use the `tinderbox` plugin:", rendered)
        self.assertIn("Write user-facing prose", rendered)
        self.assertIn("Size parallel work to the machine", rendered)
        self.assertIn("Give concise updates and a final report", rendered)
        self.assertIn("If tinderbox autosync is installed", rendered)
        self.assertNotIn("Use `swarm`", rendered)
        self.assertNotIn("isolated worktree", rendered)
        span = router_gen.find_block(rendered)
        self.assertEqual(span, (0, len(rendered)))

        no_plugin = config.default_config()
        no_plugin["packs"]["workflow_plugin"] = False
        self.assertFalse(config.is_default_router(no_plugin))
        rendered_no_plugin = router_gen.render_core(no_plugin)
        self.assertNotIn("Use the `tinderbox` plugin:", rendered_no_plugin)
        self.assertIn("Write user-facing prose", rendered_no_plugin)
        self.assertIn("Size parallel work to the machine", rendered_no_plugin)
        self.assertIn("If tinderbox autosync is installed", rendered_no_plugin)

    def test_router_split_skips_customized_setup_block(self):
        cfg = config.default_config()
        cfg["defaults"]["swarm"] = False
        src = self.home / "CLAUDE.md"
        src.write_text(
            router_gen.render_core(cfg) + "\nmy personal rules\n",
            encoding="utf-8",
        )
        core_out = self.home / "core.md"
        core_out.write_text("# stock core sentinel\n", encoding="utf-8")
        personal_out = self.home / "personal.md"

        proc = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts/router.py"),
                "split",
                str(src),
                "--core",
                str(core_out),
                "--personal",
                str(personal_out),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("warning:", proc.stdout)
        self.assertEqual(core_out.read_text(encoding="utf-8"), "# stock core sentinel\n")
        self.assertEqual(personal_out.read_text(encoding="utf-8"), "my personal rules\n")

    def test_install_router_preserves_personal_backups_and_modes(self):
        fake_root = self.home / "repo"
        skill_dir = fake_root / "skills/sample-mode"
        skill_dir.mkdir(parents=True)
        (skill_dir / "SKILL.md").write_text(
            "---\nname: sample-mode\ndescription: test\n---\n\n# Sample mode\n\nKeep answers crisp.\n",
            encoding="utf-8",
        )

        target = self.home / ".claude/CLAUDE.md"
        target.parent.mkdir(parents=True)
        target.write_text("# My personal rules\nKeep this intact.\n", encoding="utf-8")
        backup = self.home / "backups"

        with patch.object(startup, "ROOT", fake_root):
            res = router_gen.install_router(
                [target], cfg=config.default_config(), mode="sample-mode", backup=backup
            )
            self.assertEqual(res[0]["action"], "update")
            self.assertIsNotNone(res[0]["backup"])
            self.assertTrue(Path(res[0]["backup"]).is_file())
            self.assertIn("Keep this intact.", Path(res[0]["backup"]).read_text(encoding="utf-8"))

            text = target.read_text(encoding="utf-8")
            self.assertEqual(text.count("<!-- tinderbox:begin"), 1)
            self.assertEqual(text.count("<!-- tinderbox-mode:sample-mode -->"), 1)
            self.assertIn("Keep answers crisp.", text)
            self.assertIn("# My personal rules\nKeep this intact.", text)

            # Re-running with custom config replaces block in place and preserves mode & personal rules.
            custom = config.default_config()
            custom["defaults"]["swarm"] = False
            res2 = router_gen.install_router([target], cfg=custom, backup=backup)
            self.assertEqual(res2[0]["action"], "update")
            text2 = target.read_text(encoding="utf-8")
            self.assertEqual(text2.count("<!-- tinderbox:begin"), 1)
            self.assertEqual(text2.count("<!-- tinderbox-mode:sample-mode -->"), 1)
            self.assertNotIn("Use `swarm`", text2)
            self.assertIn("Keep this intact.", text2)

            # Re-running unchanged is a no-op.
            res3 = router_gen.install_router([target], cfg=custom, backup=backup)
            self.assertEqual(res3[0]["action"], "unchanged")
            self.assertIsNone(res3[0]["backup"])

            # Passing mode="" strips the mode block while keeping router + personal rules.
            router_gen.install_router([target], cfg=custom, mode="")
            text3 = target.read_text(encoding="utf-8")
            self.assertNotIn("tinderbox-mode:", text3)
            self.assertIn("Keep this intact.", text3)

    def test_install_router_refuses_damaged_block_atomically(self):
        good = self.home / "good.md"
        good.write_text("good file\n", encoding="utf-8")
        bad = self.home / "bad.md"
        bad.write_text("<!-- tinderbox:end -->\n<!-- tinderbox:begin -->\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "damaged tinderbox block"):
            router_gen.install_router([good, bad])
        self.assertEqual(good.read_text(encoding="utf-8"), "good file\n")

    def test_backup_relpath_handles_windows_drive(self):
        rel = router_gen._backup_relpath(PureWindowsPath(r"C:\work\.claude\CLAUDE.md"))
        self.assertEqual(rel.parts, ("C", "work", ".claude", "CLAUDE.md"))


class LearningPreferencesConfig(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.cwd = self.home / "repo-a"
        self.cwd.mkdir()
        self.other = self.home / "repo-b"
        self.other.mkdir()
        self.env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(("GIT_", "TINDERBOX_", "TB_", "CODEX_", "CLAUDE"))
        }
        self.env.update(
            HOME=tmp.name,
            USERPROFILE=tmp.name,
            T3CODE_THREAD_ID="thread-config-test",
        )
        self.env.pop("TINDERBOX_DATABASE_URL", None)
        marker = self.home / ".config/tinderbox/thread-activity.enabled"
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.touch()

    def write_cfg(self, data):
        cfg_file = self.home / ".config/tinderbox/config.json"
        config.save_config(data, path=cfg_file)

    def tb(self, *args, cwd=None, ok=True):
        p = subprocess.run(
            [ROOT / "bin/tb", *args],
            capture_output=True,
            env=self.env,
            cwd=cwd or self.cwd,
            text=True,
        )
        self.assertEqual(p.returncode, 0 if ok else 1, p.stdout + p.stderr)
        return json.loads(p.stdout if ok else p.stderr)

    def test_two_tasks_default(self):
        self.write_cfg({"preferences": {"activation": "two-tasks"}})
        self.tb("learn", "record", "k1", "Rule one", "--task", "t1")
        self.assertEqual(self.tb("learn", "list"), [])
        self.tb("learn", "record", "k1", "Rule one", "--task", "t2")
        listed = self.tb("learn", "list")
        self.assertEqual(len(listed), 1)
        self.assertTrue(listed[0]["active"])

    def test_one_task_activation(self):
        self.write_cfg({"preferences": {"activation": "one-task"}})
        self.tb("learn", "record", "k1", "Rule one", "--task", "t1")
        listed = self.tb("learn", "list")
        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0]["observations"], 1)
        self.assertTrue(listed[0]["active"])
        events = self.tb("learn", "activity")
        self.assertEqual(events[0]["event"], "recorded")
        self.assertTrue(events[0]["active"])

    def test_explicit_only_activation(self):
        self.write_cfg({"preferences": {"activation": "explicit-only"}})
        self.tb("learn", "record", "k1", "Rule one", "--task", "t1")
        self.tb("learn", "record", "k1", "Rule one", "--task", "t2")
        self.tb("learn", "record", "k1", "Rule one", "--task", "t3")
        self.assertEqual(self.tb("learn", "list"), [])
        events = self.tb("learn", "activity")
        self.assertTrue(all(not e["active"] for e in events))

        self.tb("learn", "record", "k1", "Rule one", "--task", "t3", "--explicit")
        listed = self.tb("learn", "list")
        self.assertEqual(len(listed), 1)
        self.assertTrue(listed[0]["active"])

    def test_default_scope_project_and_global_override(self):
        self.write_cfg(
            {"preferences": {"activation": "one-task", "default_scope": "project"}}
        )
        self.tb("learn", "record", "local-only", "Only here", "--task", "t1")
        self.assertEqual(len(self.tb("learn", "list", cwd=self.cwd)), 1)
        self.assertEqual(self.tb("learn", "list", cwd=self.other), [])

        self.tb(
            "learn",
            "record",
            "shared-rule",
            "Everywhere",
            "--task",
            "t2",
            "--global",
        )
        other_list = self.tb("learn", "list", cwd=self.other)
        self.assertEqual([r["key"] for r in other_list], ["shared-rule"])
        self.assertEqual(other_list[0]["scope"], "global")

        # --project and --global are mutually exclusive.
        p = subprocess.run(
            [
                ROOT / "bin/tb",
                "learn",
                "record",
                "bad",
                "Conflict",
                "--task",
                "t3",
                "--project",
                "--global",
            ],
            capture_output=True,
            env=self.env,
            cwd=self.cwd,
            text=True,
        )
        self.assertEqual(p.returncode, 2)
