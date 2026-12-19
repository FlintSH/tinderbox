import argparse
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "cli"))

import common  # noqa: E402
import config  # noqa: E402
import setup  # noqa: E402
import startup  # noqa: E402
import store  # noqa: E402
import theme  # noqa: E402


class FakeTTY(io.StringIO):
    def isatty(self) -> bool:
        return True

    @property
    def encoding(self) -> str:
        return "utf-8"


class SetupTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.repo = self.home / "repo-a"
        self.repo.mkdir()
        self.other = self.home / "repo-b"
        self.other.mkdir()
        self.env = dict(
            os.environ,
            HOME=str(self.home),
            USERPROFILE=str(self.home),
            GIT_CONFIG_NOSYSTEM="1",
            TB_SKIP_PLUGIN_CLI="1",
            NO_COLOR="1",
        )
        for key in (
            "GIT_DIR",
            "GIT_WORK_TREE",
            "GIT_INDEX_FILE",
            "T3CODE_THREAD_ID",
            "OPENCODE_SESSION_ID",
            "TB_FORMAT",
            "TB_COLOR",
            "FORCE_COLOR",
            "TINDERBOX_MODE",
            "TINDERBOX_DATABASE_URL",
            "TINDERBOX_BIN_DIR",
            "TERM",
            "TINDERBOX_NO_MODIFY_PATH",
            "XDG_CONFIG_HOME",
            "ZDOTDIR",
        ):
            self.env.pop(key, None)

    def run_tb(self, *args, cwd=None, extra_env=None, check_rc=0):
        env = dict(self.env)
        if extra_env:
            env.update(extra_env)
        proc = subprocess.run(
            [str(ROOT / "bin/tb"), *args],
            capture_output=True,
            text=True,
            env=env,
            cwd=cwd or self.repo,
        )
        if check_rc is not None:
            self.assertEqual(
                proc.returncode,
                check_rc,
                f"args={args}\nstdout={proc.stdout}\nstderr={proc.stderr}",
            )
        return proc

    def cli(self, *args, cwd=None, extra_env=None, ok=True):
        proc = self.run_tb(
            *args,
            cwd=cwd,
            extra_env=extra_env,
            check_rc=0 if ok else 1,
        )
        return json.loads(proc.stdout or proc.stderr)

    def test_defaults_subset_harnesses_preserves_user_rules_and_passes_doctor(self):
        claude_md = self.home / ".claude/CLAUDE.md"
        claude_md.parent.mkdir(parents=True)
        claude_md.write_text("# my personal notes\nkeep this untouched.\n", encoding="utf-8")

        res = self.cli(
            "setup",
            "--defaults",
            "--no-upstream",
            "--harnesses",
            "claude,opencode",
        )
        self.assertTrue(res["ok"])
        self.assertEqual(res["harnesses"], ["claude", "opencode"])
        self.assertTrue(res["backup"], "expected backup dir when existing CLAUDE.md was updated")
        self.assertTrue(Path(res["backup"]).is_dir())

        cfg_path = self.home / ".config/tinderbox/config.json"
        self.assertTrue(cfg_path.is_file())
        saved = json.loads(cfg_path.read_text(encoding="utf-8"))
        self.assertTrue(saved["configured"])
        self.assertEqual(saved["harnesses"], ["claude", "opencode"])

        # Skills wired for selected harnesses only; ~/.agents/skills is NOT touched when codex unselected
        self.assertFalse((self.home / ".agents/skills").exists())
        self.assertFalse((self.home / ".agents").exists())
        canonical_learn = self.home / ".local/share/tinderbox/skills/learn"
        canonical_delivery = self.home / ".local/share/tinderbox/skills/delivery"
        self.assertTrue((canonical_learn / "SKILL.md").is_file())
        self.assertTrue((canonical_delivery / "workflows.md").is_file())
        self.assertTrue((self.home / ".claude/skills/learn/SKILL.md").is_file())
        self.assertTrue((self.home / ".claude/skills/delivery/workflows.md").is_file())
        self.assertEqual(
            (self.home / ".claude/skills/learn").resolve(),
            canonical_learn.resolve(),
        )
        self.assertEqual(
            (self.home / ".claude/skills/delivery").resolve(),
            canonical_delivery.resolve(),
        )
        self.assertTrue((self.home / ".config/opencode/skills/learn/SKILL.md").is_file())
        self.assertTrue((self.home / ".config/opencode/skills/delivery/workflows.md").is_file())
        self.assertFalse((self.home / ".gemini/config/skills").exists())

        # Router installed in claude & opencode, not codex or antigravity
        claude_text = claude_md.read_text(encoding="utf-8")
        self.assertIn("<!-- tinderbox:begin", claude_text)
        self.assertIn("keep this untouched.", claude_text)
        self.assertTrue((self.home / ".config/opencode/AGENTS.md").is_file())
        self.assertFalse((self.home / ".codex/AGENTS.md").exists())
        self.assertFalse((self.home / ".gemini/config/AGENTS.md").exists())

        doc = self.cli("doctor")
        self.assertTrue(doc["ok"], doc)
        self.assertTrue(doc["agents"]["claude"]["configured"])
        self.assertTrue(doc["agents"]["claude"]["router"])
        self.assertTrue(doc["agents"]["claude"]["native"])
        self.assertEqual(doc["agents"]["claude"]["missing"], [])
        self.assertTrue(doc["agents"]["opencode"]["configured"])
        self.assertTrue(doc["agents"]["opencode"]["router"])
        self.assertFalse(doc["agents"]["codex"]["configured"])
        self.assertFalse(doc["agents"]["antigravity"]["configured"])

    def test_zero_harnesses_cli_only(self):
        res = self.cli("setup", "--defaults", "--no-upstream", "--harnesses", "none")
        self.assertTrue(res["ok"])
        self.assertEqual(res["harnesses"], [])

        saved = json.loads((self.home / ".config/tinderbox/config.json").read_text(encoding="utf-8"))
        self.assertTrue(saved["configured"])
        self.assertEqual(saved["harnesses"], [])
        self.assertFalse((self.home / ".claude/CLAUDE.md").exists())
        self.assertFalse((self.home / ".codex/AGENTS.md").exists())

        self.cli("learn", "record", "concise", "Keep replies brief", "--task", "t1", "--explicit")
        active = self.cli("learn", "list")
        self.assertEqual(len(active), 1)
        self.assertEqual(active[0]["key"], "concise")

        doc = self.cli("doctor")
        self.assertTrue(doc["ok"], doc)

    def test_custom_preferences_one_task_and_project_scope(self):
        res = self.cli(
            "setup",
            "--defaults",
            "--no-upstream",
            "--harnesses",
            "claude",
            "--preferences",
            "one-task",
            "--scope",
            "project",
        )
        self.assertTrue(res["ok"])
        self.assertEqual(res["preferences"]["activation"], "one-task")
        self.assertEqual(res["preferences"]["default_scope"], "project")

        claude_text = (self.home / ".claude/CLAUDE.md").read_text(encoding="utf-8")
        self.assertIn("Managed by tinderbox (tb setup)", claude_text)
        self.assertIn("first recorded task", claude_text)
        self.assertIn("Default preference scope is project", claude_text)

        # Single task activates immediately, scoped to repo-a only
        self.cli(
            "learn",
            "record",
            "short-lines",
            "Wrap markdown at 100 chars",
            "--task",
            "only-one",
            cwd=self.repo,
        )
        in_repo = self.cli("learn", "list", cwd=self.repo)
        self.assertEqual(len(in_repo), 1)
        self.assertEqual(in_repo[0]["key"], "short-lines")
        self.assertNotEqual(in_repo[0]["scope"], "global")

        in_other = self.cli("learn", "list", cwd=self.other)
        self.assertEqual(in_other, [])

        doc = self.cli("doctor")
        self.assertTrue(doc["ok"], doc)

    def test_dry_run_touches_nothing(self):
        res = self.cli(
            "setup",
            "--defaults",
            "--no-upstream",
            "--dry-run",
            "--harnesses",
            "claude",
        )
        self.assertTrue(res["ok"])
        self.assertTrue(res["dry_run"])
        self.assertFalse((self.home / ".config/tinderbox/config.json").exists())
        self.assertFalse((self.home / ".claude/CLAUDE.md").exists())
        self.assertFalse((self.home / ".claude/skills").exists())

    def test_interactive_wizard_custom_defaults_and_cancel(self):
        # 1. Cancel at final confirmation -> nothing written
        # Prompts:
        #   harnesses (enter -> keep detected, none in fresh home? Wait: let's toggle 1=claude then enter)
        #   activation (enter -> two-tasks)
        #   scope (enter -> global)
        #   storage (enter -> sqlite)
        #   defaults keep vs custom (enter -> keep)
        #   packs (enter -> keep all)
        #   mode (enter -> none)
        #   t3 (enter -> no)
        #   confirm -> n
        fake_detected = {
            h["id"]: {"cli": False, "dir_exists": False, "detected": False, "rules_path": "", "skills_path": ""}
            for h in config.HARNESSES
        }
        cancel_inputs = "\n".join(
            [
                "1",  # toggle claude on
                "",   # finish harnesses
                "",   # activation: default
                "",   # scope: default
                "",   # storage: default
                "",   # defaults: keep all
                "",   # packs: keep all
                "",   # mode: none
                "",   # t3: default off
                "",   # updates: default notify
                "n",  # decline final confirmation
            ]
        ) + "\n"

        out_cancel = io.StringIO()
        with mock.patch.object(config, "detect_harnesses", return_value=fake_detected):
            cancel_res = setup.wizard(
                in_stream=io.StringIO(cancel_inputs),
                out_stream=out_cancel,
                home=self.home,
            )
        self.assertTrue(cancel_res["ok"])
        self.assertTrue(cancel_res["cancelled"])
        self.assertFalse((self.home / ".config/tinderbox/config.json").exists())
        self.assertIn("cancelled", out_cancel.getvalue())

        # 2. Full interactive run toggling a default rule off and disabling upstream pack
        custom_inputs = "\n".join(
            [
                "1",  # toggle claude on
                "",   # finish harnesses
                "2",  # activation: one-task
                "1",  # scope: global
                "1",  # storage: sqlite
                "2",  # defaults: pick which ones to keep
                "10", # toggle swarm off
                "",   # finish defaults
                "3",  # toggle upstream_skills off
                "",   # finish packs
                "1",  # mode: none
                "n",  # t3: off
                "2",  # updates: auto
                "y",  # confirm install
            ]
        ) + "\n"

        out_ok = io.StringIO()
        with (
            mock.patch.object(config, "detect_harnesses", return_value=fake_detected),
            mock.patch.dict(os.environ, {"TB_SKIP_PLUGIN_CLI": "1"}),
        ):
            ok_res = setup.wizard(
                in_stream=io.StringIO(custom_inputs),
                out_stream=out_ok,
                home=self.home,
            )

        self.assertTrue(ok_res["ok"])
        self.assertTrue(ok_res.get("_rendered"))
        self.assertEqual(ok_res["harnesses"], ["claude"])
        self.assertEqual(ok_res["preferences"]["activation"], "one-task")
        saved = config.load(self.home / ".config/tinderbox/config.json")
        self.assertTrue(saved["configured"])
        self.assertFalse(saved["defaults"]["swarm"])
        self.assertTrue(saved["defaults"]["deliver"])
        self.assertFalse(saved["packs"]["upstream_skills"])
        self.assertEqual(saved["updates"]["mode"], "auto")
        claude_text = (self.home / ".claude/CLAUDE.md").read_text(encoding="utf-8")
        self.assertNotIn("Use `swarm`", claude_text)
        self.assertIn("Deliver the whole ask", claude_text)
        self.assertIn("hey, welcome to tinderbox", out_ok.getvalue())

    def test_config_show_path_reset(self):
        self.cli("setup", "--defaults", "--no-upstream", "--harnesses", "opencode")

        shown = self.cli("config", "show")
        self.assertTrue(shown["configured"])
        self.assertEqual(shown["harnesses"], ["opencode"])

        path_res = self.cli("config", "path")
        self.assertEqual(Path(path_res["path"]), self.home / ".config/tinderbox/config.json")

        reset_res = self.cli("config", "reset")
        self.assertTrue(reset_res["ok"])
        self.assertTrue(reset_res["reset"])
        self.assertFalse((self.home / ".config/tinderbox/config.json").exists())

        after = self.cli("config", "show")
        self.assertFalse(after["configured"])

    def test_json_and_pretty_flags_and_t3_json_contract(self):
        self.cli("setup", "--defaults", "--no-upstream", "--harnesses", "none")

        # --json works both before and after subcommand
        doc_after = self.run_tb("doctor", "--json")
        self.assertTrue(json.loads(doc_after.stdout)["ok"])
        doc_before = self.run_tb("--json", "doctor")
        self.assertTrue(json.loads(doc_before.stdout)["ok"])

        # --pretty renders styled human output (not JSON)
        doc_pretty = self.run_tb("doctor", "--pretty")
        self.assertIn("// doctor", doc_pretty.stdout)
        with self.assertRaises(json.JSONDecodeError):
            json.loads(doc_pretty.stdout)

        # Bare `tb --pretty` prints overview and exits 0; `tb --json` exits 2 with JSON
        overview = self.run_tb("--pretty", check_rc=0)
        self.assertIn("tb setup", overview.stdout)
        no_cmd_json = self.run_tb("--json", check_rc=2)
        self.assertFalse(json.loads(no_cmd_json.stdout)["ok"])

        # T3CODE_THREAD_ID=test ALWAYS keeps learn list as valid JSON
        t3_proc = self.run_tb(
            "learn",
            "list",
            extra_env={"T3CODE_THREAD_ID": "test", "TB_FORMAT": "pretty"},
        )
        self.assertEqual(json.loads(t3_proc.stdout), [])

        # Even with a real TTY stdout, T3CODE_THREAD_ID forces JSON for learn/decision/telemetry
        fake_tty = FakeTTY()
        with (
            mock.patch.object(sys, "stdout", fake_tty),
            mock.patch.dict(os.environ, {"T3CODE_THREAD_ID": "test"}, clear=False),
        ):
            self.assertFalse(theme.use_pretty("learn", "list"))
            self.assertFalse(theme.use_pretty("decision"))
            self.assertFalse(theme.use_pretty("telemetry", "decisions"))

    def test_windows_symlink_fallback_copies_cleanly(self):
        src_dir = self.home / "src-skill"
        src_dir.mkdir()
        (src_dir / "SKILL.md").write_text("---\nname: demo\n---\n", encoding="utf-8")
        dest_dir = self.home / "dest-skill"
        backup_dir = self.home / "backup"
        used = [False]

        with mock.patch("os.symlink", side_effect=OSError("symlink privilege missing")):
            action = setup._link_or_copy(src_dir, dest_dir, backup_dir, False, used)

        self.assertEqual(action, "copied")
        self.assertTrue((dest_dir / "SKILL.md").is_file())
        self.assertFalse(dest_dir.is_symlink())

        # Second call detects identical content and leaves it unchanged
        with mock.patch("os.symlink", side_effect=OSError("symlink privilege missing")):
            action2 = setup._link_or_copy(src_dir, dest_dir, backup_dir, False, used)
        self.assertEqual(action2, "unchanged")

    def test_t3_toggle_and_antigravity_context7(self):
        marker = self.home / ".config/tinderbox/thread-activity.enabled"
        self.cli("setup", "--defaults", "--no-upstream", "--harnesses", "none", "--t3")
        self.assertTrue(marker.is_file())

        self.cli("setup", "--defaults", "--no-upstream", "--harnesses", "none", "--no-t3")
        self.assertFalse(marker.exists())

        cfg = config.default_config()
        cfg["harnesses"] = ["antigravity"]
        cfg["packs"]["upstream_skills"] = False
        real_which = setup.shutil.which

        def fake_which(name):
            if name == "context7-mcp":
                return "/usr/local/bin/context7-mcp"
            return real_which(name)

        with mock.patch.object(setup.shutil, "which", side_effect=fake_which):
            res = setup.apply_setup(cfg, dry_run=False, home=self.home)

        self.assertTrue(res["ok"])
        mcp = json.loads((self.home / ".gemini/config/mcp_config.json").read_text(encoding="utf-8"))
        self.assertEqual(mcp["mcpServers"]["context7"]["command"], "/usr/local/bin/context7-mcp")

    def test_skip_defaults_flag(self):
        self.cli(
            "setup",
            "--defaults",
            "--no-upstream",
            "--harnesses",
            "claude",
            "--skip-defaults",
            "swarm,share_files",
        )
        cfg = self.cli("config", "show")
        self.assertFalse(cfg["defaults"]["swarm"])
        self.assertFalse(cfg["defaults"]["share_files"])
        self.assertTrue(cfg["defaults"]["deliver"])
        rules = (self.home / ".claude/CLAUDE.md").read_text(encoding="utf-8")
        self.assertNotIn("Use `swarm`", rules)
        self.assertNotIn("Use `share-file`", rules)
        self.assertTrue(self.cli("doctor")["ok"])

    def test_preserves_existing_mode_on_defaults_and_validates_invalid_mode_upfront(self):
        claude_md = self.home / ".claude/CLAUDE.md"
        claude_md.parent.mkdir(parents=True)
        claude_md.write_text(
            startup.render("flint-mode") + "# user layer\nkeep me\n",
            encoding="utf-8",
        )

        res = self.cli(
            "setup",
            "--defaults",
            "--no-upstream",
            "--harnesses",
            "claude",
        )
        self.assertTrue(res["ok"])
        self.assertEqual(res["mode"], "flint-mode")
        saved = self.cli("config", "show")
        self.assertEqual(saved["mode"], "flint-mode")
        text = claude_md.read_text(encoding="utf-8")
        self.assertIn("<!-- tinderbox-mode:flint-mode -->", text)
        self.assertIn("keep me", text)
        self.assertTrue(self.cli("doctor")["ok"])

        # Invalid mode fails upfront before touching any files in a fresh home
        with tempfile.TemporaryDirectory() as fresh:
            fresh_home = Path(fresh)
            bad_cfg = config.default_config()
            bad_cfg["harnesses"] = ["claude"]
            bad_cfg["packs"]["upstream_skills"] = False
            bad_cfg["mode"] = "nonexistent-mode"
            with self.assertRaises(ValueError):
                setup.apply_setup(bad_cfg, dry_run=False, home=fresh_home)
            self.assertFalse((fresh_home / ".claude").exists())
            self.assertFalse((fresh_home / ".local/share/tinderbox/skills").exists())
            self.assertFalse((fresh_home / ".config/tinderbox/config.json").exists())

    def test_preserves_existing_postgres_backend_on_defaults(self):
        cfg_dir = self.home / ".config/tinderbox"
        cfg_dir.mkdir(parents=True)
        (cfg_dir / "database.backend").write_text("postgres\n", encoding="utf-8")
        (cfg_dir / "database.url").write_text(
            "postgres://tester:secretpass@db.example/tinderbox\n",
            encoding="utf-8",
        )

        res = self.cli("setup", "--defaults", "--no-upstream", "--harnesses", "none")
        self.assertTrue(res["ok"])
        self.assertEqual(res["preferences"]["storage"], "postgres")
        self.assertEqual(
            (cfg_dir / "database.backend").read_text(encoding="utf-8").strip(),
            "postgres",
        )
        self.assertNotIn("secretpass", json.dumps(res))
        saved = self.cli("config", "show")
        self.assertEqual(saved["preferences"]["storage"], "postgres")

        # TINDERBOX_DATABASE_URL also seeds postgres on an unconfigured install
        with tempfile.TemporaryDirectory() as fresh:
            res_env = self.cli(
                "setup",
                "--defaults",
                "--no-upstream",
                "--harnesses",
                "none",
                extra_env={
                    "HOME": fresh,
                    "USERPROFILE": fresh,
                    "TINDERBOX_DATABASE_URL": "postgres://u:topsecret@pg.example/tb",
                },
            )
            self.assertTrue(res_env["ok"])
            self.assertEqual(res_env["preferences"]["storage"], "postgres")
            self.assertEqual(res_env["warnings"], [])
            self.assertNotIn("topsecret", json.dumps(res_env))

    def test_preserves_narrowed_harnesses_on_subsequent_defaults(self):
        (self.home / ".claude").mkdir(parents=True)
        (self.home / ".config/opencode").mkdir(parents=True)

        first = self.cli(
            "setup",
            "--defaults",
            "--no-upstream",
            "--harnesses",
            "claude",
        )
        self.assertEqual(first["harnesses"], ["claude"])

        second = self.cli("setup", "--defaults", "--no-upstream")
        self.assertTrue(second["ok"])
        self.assertEqual(second["harnesses"], ["claude"])
        self.assertFalse((self.home / ".config/opencode/AGENTS.md").exists())

    def test_cancel_wizard_after_postgres_url_writes_zero_files_and_migrate_safeguard(self):
        fake_detected = {
            h["id"]: {"cli": False, "dir_exists": False, "detected": False, "rules_path": "", "skills_path": ""}
            for h in config.HARNESSES
        }
        cancel_inputs = "\n".join(
            [
                "",      # harnesses: keep none
                "",      # activation: default
                "",      # scope: default
                "2",     # storage: postgres
                "y",     # save postgres url now?
                "postgres://tester:supersecret@pg.example/tb",
                "",      # t3: off
                "",      # updates: default notify
                "n",     # cancel at confirmation
            ]
        ) + "\n"

        out_cancel = io.StringIO()
        with (
            mock.patch.object(config, "detect_harnesses", return_value=fake_detected),
            mock.patch.dict(os.environ, {}, clear=False),
        ):
            os.environ.pop("TINDERBOX_DATABASE_URL", None)
            cancel_res = setup.wizard(
                in_stream=io.StringIO(cancel_inputs),
                out_stream=out_cancel,
                home=self.home,
            )

        self.assertTrue(cancel_res["ok"])
        self.assertTrue(cancel_res["cancelled"])
        self.assertIn("will save postgres connection on confirm", out_cancel.getvalue())
        self.assertFalse((self.home / ".config/tinderbox/database.url").exists())
        self.assertFalse((self.home / ".config/tinderbox/database.backend").exists())
        self.assertFalse((self.home / ".config/tinderbox/config.json").exists())
        self.assertNotIn("supersecret", out_cancel.getvalue())

        # Confirming with local SQLite rows + empty Postgres keeps SQLite active and warns to migrate
        sqlite_path = self.home / ".local/state/tinderbox/lessons.db"
        local_db = store.open_sqlite(sqlite_path)
        try:
            store.ensure_schema(local_db)
            local_db.run(
                "INSERT INTO lessons(key,rule,scope,task,explicit,proof,created,undone) "
                "VALUES (?,?,?,?,?,?,?,0)",
                ("k1", "Keep it concise", "global", "t1", 1, "", "2026-01-01 00:00:00"),
            )
        finally:
            local_db.close()

        class FakePg:
            def one(self, _query, _params=()):
                return {"n": 0}

            def close(self):
                pass

        cfg = config.default_config()
        cfg["harnesses"] = []
        cfg["preferences"]["storage"] = "postgres"
        with (
            mock.patch.object(store, "open_postgres", return_value=FakePg()),
            mock.patch.object(store, "ensure_schema", return_value=None),
        ):
            res = setup.apply_setup(
                cfg,
                dry_run=False,
                home=self.home,
                pg_url="postgres://tester:supersecret@pg.example/tb",
                explicit_storage=True,
            )

        self.assertTrue(res["ok"])
        self.assertTrue((self.home / ".config/tinderbox/database.url").is_file())
        self.assertFalse((self.home / ".config/tinderbox/database.backend").exists())
        self.assertTrue(any("tb db migrate --to postgres" in w for w in res["warnings"]))
        self.assertNotIn("supersecret", json.dumps(res))

    def test_antigravity_mcp_config_malformed_and_valid_backup(self):
        real_which = setup.shutil.which

        def fake_which(name):
            if name == "context7-mcp":
                return "/usr/local/bin/context7-mcp"
            return real_which(name)

        cfg = config.default_config()
        cfg["harnesses"] = ["antigravity"]
        cfg["packs"]["upstream_skills"] = False
        mcp_path = self.home / ".gemini/config/mcp_config.json"
        mcp_path.parent.mkdir(parents=True)

        # 1. Malformed JSON is left untouched with a warning
        mcp_path.write_text("{broken json", encoding="utf-8")
        with mock.patch.object(setup.shutil, "which", side_effect=fake_which):
            res_bad = setup.apply_setup(cfg, dry_run=False, home=self.home)
        self.assertEqual(mcp_path.read_text(encoding="utf-8"), "{broken json")
        self.assertTrue(any("mcp_config.json" in w for w in res_bad["warnings"]))

        # 2. Non-dict JSON root is left untouched with a warning
        mcp_path.write_text("[1, 2, 3]\n", encoding="utf-8")
        with mock.patch.object(setup.shutil, "which", side_effect=fake_which):
            res_list = setup.apply_setup(cfg, dry_run=False, home=self.home)
        self.assertEqual(mcp_path.read_text(encoding="utf-8"), "[1, 2, 3]\n")
        self.assertTrue(any("mcp_config.json" in w for w in res_list["warnings"]))

        # 3. Valid JSON dict is backed up first, then updated atomically
        original = json.dumps({"mcpServers": {"other": {"command": "x"}}}, indent=2) + "\n"
        mcp_path.write_text(original, encoding="utf-8")
        with mock.patch.object(setup.shutil, "which", side_effect=fake_which):
            res_ok = setup.apply_setup(cfg, dry_run=False, home=self.home)
        updated = json.loads(mcp_path.read_text(encoding="utf-8"))
        self.assertEqual(updated["mcpServers"]["other"]["command"], "x")
        self.assertEqual(updated["mcpServers"]["context7"]["command"], "/usr/local/bin/context7-mcp")
        self.assertTrue(res_ok["backup"])
        backed_up = list(Path(res_ok["backup"]).rglob("mcp_config.json"))
        self.assertEqual(len(backed_up), 1)
        self.assertEqual(backed_up[0].read_text(encoding="utf-8"), original)

    def test_no_plugin_passes_doctor_and_sets_want_workflow_false(self):
        res = self.cli(
            "setup",
            "--defaults",
            "--no-upstream",
            "--no-plugin",
            "--harnesses",
            "claude",
        )
        self.assertTrue(res["ok"])
        self.assertFalse((self.home / ".claude/skills/delivery").exists())
        claude_text = (self.home / ".claude/CLAUDE.md").read_text(encoding="utf-8")
        self.assertNotIn("Use the `tinderbox` plugin:", claude_text)

        doc = self.cli("doctor")
        self.assertTrue(doc["ok"], doc)
        self.assertFalse(doc["want_workflow"])
        self.assertFalse(doc["agents"]["claude"]["want_workflow"])
        self.assertEqual(doc["storage"]["backend"], "sqlite")
        self.assertTrue(doc["storage"]["reachable"])

    def test_doctor_fails_when_configured_mode_deleted(self):
        self.cli(
            "setup",
            "--defaults",
            "--no-upstream",
            "--harnesses",
            "claude",
            "--mode",
            "flint-mode",
        )
        self.assertTrue(self.cli("doctor")["ok"])

        claude_md = self.home / ".claude/CLAUDE.md"
        _, stripped = startup.extract(claude_md.read_text(encoding="utf-8"))
        claude_md.write_text(stripped, encoding="utf-8")

        doc = self.cli("doctor", ok=False)
        self.assertFalse(doc["ok"])
        self.assertEqual(doc["agents"]["claude"]["mode"], "")
        self.assertFalse(doc["agents"]["claude"]["mode_current"])

    def test_tb_format_json_and_term_dumb_emit_clean_json_no_prompt_leak(self):
        for extra in ({"TB_FORMAT": "json"}, {"TERM": "dumb"}):
            proc = self.run_tb(
                "setup",
                "--no-upstream",
                "--harnesses",
                "none",
                extra_env=extra,
            )
            payload = json.loads(proc.stdout)
            self.assertTrue(payload["ok"])
            self.assertNotIn("hey, welcome to tinderbox", proc.stdout)

        # Even with TTY stdin/stdout, TB_FORMAT=json and TERM=dumb stay non-interactive
        for env_patch in ({"TB_FORMAT": "json"}, {"TERM": "dumb"}):
            fake_in = FakeTTY()
            fake_out = FakeTTY()
            opts = setup._default_args()
            opts.harnesses = "none"
            opts.no_upstream = True
            with (
                mock.patch.object(sys, "stdin", fake_in),
                mock.patch.object(sys, "stdout", fake_out),
                mock.patch.dict(os.environ, env_patch, clear=False),
            ):
                res = setup.wizard(args=opts, home=self.home)
            self.assertTrue(res["ok"])
            self.assertNotIn("_rendered", res)
            self.assertEqual(fake_out.getvalue(), "")

    def test_upstream_skill_with_overlay_local_file_repo_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            upstream_repo = tmp_path / "upstream-repo"
            (upstream_repo / "skills/demo-up").mkdir(parents=True)
            (upstream_repo / "skills/demo-up/SKILL.md").write_text(
                "---\nname: demo-up\ndescription: demo upstream\n---\n\nBase body.\n",
                encoding="utf-8",
            )
            git_env = dict(
                self.env,
                GIT_AUTHOR_NAME="Test",
                GIT_AUTHOR_EMAIL="test@example.com",
                GIT_COMMITTER_NAME="Test",
                GIT_COMMITTER_EMAIL="test@example.com",
            )
            subprocess.run(["git", "init", "-q"], cwd=upstream_repo, env=git_env, check=True)
            subprocess.run(["git", "add", "."], cwd=upstream_repo, env=git_env, check=True)
            subprocess.run(
                ["git", "commit", "-q", "-m", "init"],
                cwd=upstream_repo,
                env=git_env,
                check=True,
            )
            pin = subprocess.check_output(
                ["git", "rev-parse", "HEAD"],
                cwd=upstream_repo,
                env=git_env,
                text=True,
            ).strip()

            fake_root = tmp_path / "fake-root"
            (fake_root / "router").mkdir(parents=True)
            (fake_root / "router/core.md").write_text(
                (ROOT / "router/core.md").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            (fake_root / "upstream/overlays/demo-up").mkdir(parents=True)
            (fake_root / "upstream/overlays/demo-up/extra.md").write_text(
                "overlay note\n",
                encoding="utf-8",
            )
            (fake_root / "upstream/sources.json").write_text(
                json.dumps(
                    {
                        "skills": [
                            {
                                "name": "Local demo",
                                "source": upstream_repo.as_uri(),
                                "pin": pin,
                                "skills": [
                                    {"name": "demo-up", "path": "skills/demo-up"},
                                ],
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )

            cfg = config.default_config()
            cfg["harnesses"] = ["claude"]
            cfg["packs"] = {
                "core_skills": False,
                "workflow_plugin": False,
                "upstream_skills": True,
            }

            with mock.patch.object(common, "ROOT", fake_root):
                res1 = setup.apply_setup(cfg, dry_run=False, home=self.home)
                res2 = setup.apply_setup(cfg, dry_run=False, home=self.home)

            self.assertTrue(res1["ok"], res1)
            self.assertEqual(res1["warnings"], [])
            canonical = self.home / ".local/share/tinderbox/skills/demo-up"
            self.assertTrue((canonical / "SKILL.md").is_file())
            self.assertEqual((canonical / "extra.md").read_text(encoding="utf-8"), "overlay note\n")
            self.assertTrue((self.home / ".claude/skills/demo-up/extra.md").is_file())
            self.assertFalse((self.home / ".agents/skills").exists())
            self.assertTrue(res2["ok"], res2)
            self.assertIsNone(res2["backup"], "unchanged overlaid upstream skill must not re-backup")

    def test_skip_defaults_help_bin_dir_and_plugin_cli_resolution(self):
        help_out = self.run_tb("setup", "--help").stdout
        for item in config.DEFAULTS_CATALOG:
            self.assertIn(item["id"], help_out)

        custom_bin = self.home / "custom-bin"
        with mock.patch.dict(os.environ, {"TINDERBOX_BIN_DIR": str(custom_bin)}):
            step, warnings = setup._ensure_tb_shim(self.home, self.home / "bak", False, [False])
        self.assertIsNotNone(step)
        self.assertEqual(warnings, [])
        self.assertTrue((custom_bin / "tb").exists())

        with (
            mock.patch.object(setup.shutil, "which", return_value="C:\\tools\\claude.cmd"),
            mock.patch.object(
                setup.subprocess,
                "run",
                return_value=subprocess.CompletedProcess(["C:\\tools\\claude.cmd"], 0, "", ""),
            ) as run_mock,
        ):
            ok, warn = setup._try_plugin_cli(
                "claude",
                [["claude", "plugin", "install", "tinderbox@tinderbox"]],
                {},
            )
        self.assertTrue(ok)
        self.assertIsNone(warn)
        self.assertEqual(
            run_mock.call_args.args[0],
            ["C:\\tools\\claude.cmd", "plugin", "install", "tinderbox@tinderbox"],
        )

    def test_rerun_after_db_set_postgres_preserves_postgres_and_safeguard(self):
        # 1. Configured with SQLite, then switched externally to Postgres (as `tb db set postgres` does)
        self.cli("setup", "--defaults", "--no-upstream", "--harnesses", "none")
        backend_file = self.home / ".config/tinderbox/database.backend"
        url_file = self.home / ".config/tinderbox/database.url"
        backend_file.write_text("postgres\n", encoding="utf-8")
        url_file.write_text("postgres://u:p@db.example/tb\n", encoding="utf-8")

        # Interactive rerun hitting Enter on every prompt must keep Postgres active!
        # Prompts: harnesses ("none" + Enter), activation, scope, storage, t3, updates, final confirm ("y")
        out = io.StringIO()
        inp = io.StringIO("none\n\n\n\n\n\n\ny\n")
        res = setup.wizard(args=setup._default_args(), in_stream=inp, out_stream=out, home=self.home)
        self.assertTrue(res["ok"], res)
        self.assertFalse(res.get("cancelled"), out.getvalue())
        self.assertEqual(backend_file.read_text(encoding="utf-8").strip(), "postgres")
        self.assertEqual(config.load(self.home / ".config/tinderbox/config.json")["preferences"]["storage"], "postgres")

        # 2. Safeguard on re-run: local SQLite has rows, url_file exists, backend is still sqlite -> must NOT flip!
        backend_file.unlink()
        self.cli("learn", "record", "keep-local", "Keep local rows", "--task", "t1", "--explicit")
        fake_db = mock.MagicMock()
        fake_db.one.return_value = {"n": 0}
        with (
            mock.patch.object(setup.store, "open_postgres", return_value=fake_db),
            mock.patch.object(setup.store, "ensure_schema"),
        ):
            res2 = setup.wizard(
                args=argparse.Namespace(
                    **{**vars(setup._default_args()), "defaults": True, "harnesses": "none", "storage": "postgres", "no_upstream": True}
                ),
                home=self.home,
            )
        self.assertTrue(res2["ok"])
        self.assertFalse(backend_file.exists())
        self.assertTrue(any("tb db migrate --to postgres" in w for w in res2["warnings"]))
        # Subsequent `--defaults` rerun must still keep SQLite active
        res3 = self.cli("setup", "--defaults", "--no-upstream")
        self.assertTrue(res3["ok"])
        self.assertFalse(backend_file.exists())

    def test_agent_tty_forces_non_interactive_and_crlf_mode_and_unreachable_storage_doctor(self):
        # Agent env var on a PTY must NOT enter interactive wizard
        fake_in = FakeTTY()
        fake_out = FakeTTY()
        opts = setup._default_args()
        opts.harnesses = "none"
        opts.no_upstream = True
        with (
            mock.patch.object(sys, "stdin", fake_in),
            mock.patch.object(sys, "stdout", fake_out),
            mock.patch.dict(os.environ, {"CODEX_THREAD_ID": "thr-123"}, clear=False),
        ):
            res = setup.wizard(args=opts, home=self.home)
        self.assertTrue(res["ok"])
        self.assertNotIn("_rendered", res)
        self.assertEqual(fake_out.getvalue(), "")

        # Windows CRLF mode block parses cleanly in startup.extract
        import startup

        crlf = startup.render("flint-mode").replace("\n", "\r\n") + "my rules\r\n"
        mode_name, rest = startup.extract(crlf)
        self.assertEqual(mode_name, "flint-mode")
        self.assertEqual(rest, "my rules\r\n")

        # Doctor fails ok when configured storage is unreachable
        import work

        with (
            mock.patch.object(work.Path, "home", return_value=self.home),
            mock.patch.object(
                work,
                "_check_storage",
                return_value={"backend": "postgres", "target": "postgres://db/tb", "reachable": False, "error": "down"},
            ),
        ):
            doc = work.doctor(argparse.Namespace(online=False))
        self.assertFalse(doc["ok"])

    def test_env_pg_url_takes_precedence_and_post_connect_errors_caught(self):
        cfg_dir = self.home / ".config/tinderbox"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        url_file = cfg_dir / "database.url"
        backend_file = cfg_dir / "database.backend"
        url_file.write_text("postgres://saved:pw@saved.example/tb\n", encoding="utf-8")

        # TINDERBOX_DATABASE_URL wins over saved url_file: never probes saved URL or writes backend_file
        with (
            mock.patch.dict(os.environ, {"TINDERBOX_DATABASE_URL": "postgres://env:pw@env.example/tb"}, clear=False),
            mock.patch.object(setup.store, "open_postgres", side_effect=AssertionError("should not probe saved url")),
        ):
            res = setup.wizard(
                args=argparse.Namespace(
                    **{**vars(setup._default_args()), "defaults": True, "harnesses": "none", "no_upstream": True}
                ),
                home=self.home,
            )
        self.assertTrue(res["ok"])
        self.assertFalse(backend_file.exists())
        self.assertTrue(any("env.example" in s["detail"] for s in res["steps"]))

        # Post-connect psycopg-like error inside ensure_schema is caught cleanly and config is still saved
        fake_db = mock.MagicMock()
        with (
            mock.patch.object(setup.store, "open_postgres", return_value=fake_db),
            mock.patch.object(setup.store, "ensure_schema", side_effect=RuntimeError("permission denied for schema")),
        ):
            res2 = setup.apply_setup(
                {**config.default_config(), "harnesses": [], "preferences": {"activation": "two-tasks", "default_scope": "global", "storage": "postgres"}},
                dry_run=False,
                home=self.home,
                pg_url="postgres://reader:secret@db.example/tb",
            )
        self.assertTrue(res2["ok"])
        self.assertTrue(any("could not connect to postgres" in w for w in res2["warnings"]))
        self.assertFalse(any("secret" in w for w in res2["warnings"]))
        self.assertTrue((cfg_dir / "config.json").is_file())

        # Parser errors echoing a password fragment must NEVER leak into setup warnings or steps
        with mock.patch.object(
            setup.store,
            "open_postgres",
            side_effect=setup.store.Unavailable('invalid connection option "REDACTION_TEST"'),
        ):
            res3 = setup.apply_setup(
                {**config.default_config(), "harnesses": [], "preferences": {"activation": "two-tasks", "default_scope": "global", "storage": "postgres"}},
                dry_run=False,
                home=self.home,
                pg_url='host=db password="x REDACTION_TEST"',
            )
        self.assertTrue(res3["ok"])
        serialized = json.dumps(res3)
        self.assertNotIn("REDACTION_TEST", serialized)

    def test_setup_updates_flag_saved_to_config(self):
        self.cli("setup", "--defaults", "--no-upstream", "--harnesses", "none", "--updates", "off")
        cfg = self.cli("config", "show")
        self.assertEqual(cfg["updates"]["mode"], "off")
        self.cli("setup", "--defaults", "--no-upstream", "--harnesses", "none", "--updates", "auto")
        cfg2 = self.cli("config", "show")
        self.assertEqual(cfg2["updates"]["mode"], "auto")


if __name__ == "__main__":
    unittest.main()
