import argparse
import http.server
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "cli"))

import common  # noqa: E402
import config  # noqa: E402
import theme  # noqa: E402
import updates  # noqa: E402


_ENV_CLEAR = (
    "TINDERBOX_DATABASE_URL",
    "TINDERBOX_REPO",
    "TB_NO_UPDATE_CHECK",
    "TB_UPDATE_URL",
    "TB_UPDATE_CHECK_INTERVAL",
    "CI",
    "T3CODE_THREAD_ID",
    "OPENCODE_SESSION_ID",
    "CLAUDECODE",
    "CLAUDE_CODE_ENTRYPOINT",
    "CODEX_THREAD_ID",
    "CODEX_SANDBOX",
    "ANTIGRAVITY_AGENT",
    "ANTIGRAVITY_SESSION",
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
)


class _MockReleaseServer:
    """Tiny local HTTP server returning configurable release payloads."""

    def __init__(self, handler_fn):
        self._handler_fn = handler_fn
        self.requests = 0

        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                outer.requests += 1
                status, body = outer._handler_fn(self.path, self.headers)
                if isinstance(body, (dict, list)):
                    raw = json.dumps(body).encode("utf-8")
                    ctype = "application/json"
                else:
                    raw = str(body).encode("utf-8")
                    ctype = "text/plain"
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, format, *args):
                return

        self._server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        host, port = self._server.server_address
        self.url = f"http://{host}:{port}/releases/latest"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def close(self):
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=2)


def _git(repo: Path, *args: str) -> str:
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith("GIT_")
    }
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_AUTHOR_NAME"] = "Test Author"
    env["GIT_AUTHOR_EMAIL"] = "test@example.com"
    env["GIT_COMMITTER_NAME"] = "Test Author"
    env["GIT_COMMITTER_EMAIL"] = "test@example.com"
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        text=True,
        capture_output=True,
        env=env,
        check=True,
    )
    return proc.stdout.strip()


def _create_release_repos(base: Path) -> tuple[Path, Path]:
    """Create a bare origin repo and a clean clone with tags v0.2.0 and v0.2.1."""
    origin_parent = base / "remotes" / "FlintSH"
    origin_parent.mkdir(parents=True)
    bare = origin_parent / "tinderbox.git"
    subprocess.run(
        ["git", "init", "--bare", str(bare)],
        check=True,
        capture_output=True,
        text=True,
    )

    seed = base / "seed"
    seed.mkdir()
    _git(seed, "init", "-b", "main")
    _git(seed, "remote", "add", "origin", bare.as_uri())

    (seed / "VERSION").write_text("0.2.0\n", encoding="utf-8")
    (seed / "router").mkdir()
    (seed / "router/core.md").write_text(
        "<!-- tinderbox:begin -->\n# v0.2.0 core\n<!-- tinderbox:end -->\n",
        encoding="utf-8",
    )
    skill_dir = seed / "skills/demo-skill"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(
        "---\nname: demo-skill\ndescription: v0.2.0 skill\n---\n\nVersion 0.2.0\n",
        encoding="utf-8",
    )
    _git(seed, "add", ".")
    _git(seed, "commit", "-m", "release v0.2.0")
    _git(seed, "tag", "v0.2.0")
    _git(seed, "push", "origin", "main", "--tags")

    # Clone checkout at v0.2.0 before v0.2.1 is pushed.
    checkout = base / "checkout"
    subprocess.run(
        ["git", "clone", bare.as_uri(), str(checkout)],
        check=True,
        capture_output=True,
        text=True,
    )
    _git(checkout, "-c", "advice.detachedHead=false", "checkout", "v0.2.0")

    # Push v0.2.1 to origin with updated skill and router.
    (seed / "VERSION").write_text("0.2.1\n", encoding="utf-8")
    (seed / "router/core.md").write_text(
        "<!-- tinderbox:begin -->\n# v0.2.1 core\n<!-- tinderbox:end -->\n",
        encoding="utf-8",
    )
    (skill_dir / "SKILL.md").write_text(
        "---\nname: demo-skill\ndescription: v0.2.1 skill\n---\n\nVersion 0.2.1\n",
        encoding="utf-8",
    )
    _git(seed, "add", ".")
    _git(seed, "commit", "-m", "release v0.2.1")
    _git(seed, "tag", "v0.2.1")
    _git(seed, "push", "origin", "main", "--tags")

    return bare, checkout


class UpdateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.state_dir = self.home / ".local/state/tinderbox"
        self.cfg_dir = self.home / ".config/tinderbox"
        self.cfg_file = self.cfg_dir / "config.json"

        self._saved_env = dict(os.environ)
        self.addCleanup(self._restore_env)
        for key in _ENV_CLEAR:
            os.environ.pop(key, None)
        os.environ["HOME"] = str(self.home)
        os.environ["USERPROFILE"] = str(self.home)
        os.environ["TB_SKIP_PLUGIN_CLI"] = "1"
        os.environ["NO_COLOR"] = "1"

        self._state_patch = mock.patch.object(common, "STATE", self.state_dir)
        self._cfg_patch = mock.patch.object(common, "CONFIG", self.cfg_dir)
        self._state_patch.start()
        self._cfg_patch.start()
        self.addCleanup(self._state_patch.stop)
        self.addCleanup(self._cfg_patch.stop)

    def _restore_env(self):
        os.environ.clear()
        os.environ.update(self._saved_env)

    def test_semver_helpers_and_calver_ignored(self):
        self.assertEqual(updates.parse_semver("v0.2.0"), (0, 2, 0))
        self.assertEqual(updates.parse_semver("0.2.1"), (0, 2, 1))
        self.assertEqual(updates.parse_semver("  v1.12.3  "), (1, 12, 3))
        # CalVer tags must be ignored.
        self.assertIsNone(updates.parse_semver("v2026.12.19"))
        self.assertIsNone(updates.parse_semver("2026.12.19"))
        self.assertIsNone(updates.parse_semver("v2000.0.1"))
        self.assertIsNone(updates.parse_semver("v0.2.0-rc1"))
        self.assertIsNone(updates.parse_semver("not-a-tag"))
        self.assertIsNone(updates.parse_semver(None))

        self.assertEqual(updates.format_version("0.2.1"), "v0.2.1")
        self.assertEqual(updates.format_version("v0.2.1"), "v0.2.1")
        self.assertEqual(updates.format_version((0, 3, 0)), "v0.3.0")

        self.assertTrue(updates.is_newer("0.2.1", "0.2.0"))
        self.assertTrue(updates.is_newer("v1.0.0", "0.9.9"))
        self.assertFalse(updates.is_newer("0.2.0", "0.2.0"))
        self.assertFalse(updates.is_newer("0.1.9", "0.2.0"))
        self.assertFalse(updates.is_newer("v2026.12.19", "0.2.0"))
        self.assertFalse(updates.is_newer(None, "0.2.0"))

    def test_config_updates_mode_validation(self):
        default_cfg = config.load(self.cfg_file)
        self.assertEqual(default_cfg["updates"], {"mode": "notify"})
        self.assertEqual(config.update_mode(default_cfg), "notify")
        self.assertEqual(set(config.UPDATE_MODES.keys()), {"notify", "auto", "off"})

        for mode in ("notify", "auto", "off"):
            saved = config.save_config({"updates": {"mode": mode}}, path=self.cfg_file)
            self.assertEqual(saved["updates"]["mode"], mode)
            self.assertEqual(config.update_mode(config.load(self.cfg_file)), mode)

        with self.assertRaises(ValueError):
            config.save_config({"updates": {"mode": "weekly"}}, path=self.cfg_file)
        with self.assertRaises(ValueError):
            config.save_config({"updates": "auto"}, path=self.cfg_file)

    def test_fetch_latest_success_filters_and_error_cache(self):
        state = {"mode": "ok"}

        def handle(_path, headers):
            self.assertEqual(headers.get("User-Agent"), "tinderbox-cli")
            self.assertEqual(headers.get("Accept"), "application/vnd.github+json")
            if state["mode"] == "ok":
                return 200, {
                    "tag_name": "v0.3.0",
                    "html_url": "https://github.com/FlintSH/tinderbox/releases/tag/v0.3.0",
                    "draft": False,
                    "prerelease": False,
                }
            if state["mode"] == "bad_html":
                return 200, {
                    "tag_name": "v0.3.1",
                    "html_url": "javascript:alert(1)",
                    "draft": False,
                    "prerelease": False,
                }
            if state["mode"] == "prerelease":
                return 200, {
                    "tag_name": "v0.4.0",
                    "html_url": "https://github.com/FlintSH/tinderbox/releases/tag/v0.4.0",
                    "draft": False,
                    "prerelease": True,
                }
            if state["mode"] == "calver":
                return 200, {
                    "tag_name": "v2026.12.19",
                    "html_url": "https://github.com/FlintSH/tinderbox/releases/tag/v2026.12.19",
                    "draft": False,
                    "prerelease": False,
                }
            return 500, "boom"

        srv = _MockReleaseServer(handle)
        self.addCleanup(srv.close)
        os.environ["TB_UPDATE_URL"] = srv.url

        res = updates.fetch_latest(state_dir=self.state_dir)
        self.assertEqual(res["latest"], "0.3.0")
        self.assertEqual(res["tag"], "v0.3.0")
        self.assertTrue(res["url"].startswith("https://"))
        self.assertIsNone(res["error"])
        cached = json.loads((self.state_dir / "update-check.json").read_text(encoding="utf-8"))
        self.assertEqual(cached["latest"], "0.3.0")

        # Non-HTTPS html_url is omitted.
        state["mode"] = "bad_html"
        res2 = updates.fetch_latest(state_dir=self.state_dir)
        self.assertEqual(res2["latest"], "0.3.1")
        self.assertIsNone(res2["url"])

        # Network/HTTP failure preserves previous latest and caches unreachable error.
        state["mode"] = "fail"
        res_err = updates.fetch_latest(state_dir=self.state_dir)
        self.assertEqual(res_err["error"], "unreachable")
        self.assertEqual(res_err["latest"], "0.3.1")
        self.assertIsInstance(res_err["checked_at"], int)

        # Prerelease and CalVer tags are ignored.
        state["mode"] = "prerelease"
        res_pre = updates.fetch_latest(state_dir=self.state_dir)
        self.assertIsNone(res_pre["latest"])
        self.assertIsNone(res_pre["error"])

        state["mode"] = "calver"
        res_cal = updates.fetch_latest(state_dir=self.state_dir)
        self.assertIsNone(res_cal["latest"])
        self.assertIsNone(res_cal["error"])

        # Reject non-HTTPS non-localhost URLs.
        for bad_url in (
            "http://example.com/releases/latest",
            "file:///tmp/release.json",
            "ftp://example.com/releases/latest",
        ):
            os.environ["TB_UPDATE_URL"] = bad_url
            with self.assertRaises(ValueError):
                updates.fetch_latest(state_dir=self.state_dir)

    def test_detect_install_git_dev_and_wheel_kinds(self):
        bare, checkout = _create_release_repos(self.home / "repos")

        # Detached HEAD at release tag with matching repo path.
        info = updates.detect_install(root=checkout)
        self.assertEqual(info["kind"], "git")
        self.assertEqual(info["branch"], "")
        self.assertFalse(info["dirty"])
        self.assertTrue(info["auto_safe"])

        # Clean main branch matching expected repo.
        _git(checkout, "checkout", "main")
        info_main = updates.detect_install(root=checkout)
        self.assertEqual(info_main["kind"], "git")
        self.assertEqual(info_main["branch"], "main")
        self.assertTrue(info_main["auto_safe"])

        # Redacts user:pass in HTTPS origin URL.
        _git(
            checkout,
            "remote",
            "set-url",
            "origin",
            "https://alice:secret-token@github.com/FlintSH/tinderbox.git",
        )
        info_cred = updates.detect_install(root=checkout)
        self.assertEqual(info_cred["kind"], "git")
        self.assertTrue(info_cred["auto_safe"])
        self.assertNotIn("secret-token", info_cred["origin"])
        self.assertIn("***@github.com", info_cred["origin"])

        # Unrelated origin is not auto_safe.
        _git(checkout, "remote", "set-url", "origin", "https://github.com/other/fork.git")
        info_fork = updates.detect_install(root=checkout)
        self.assertEqual(info_fork["kind"], "git")
        self.assertFalse(info_fork["auto_safe"])

        # Restore origin and test feature branch -> dev.
        _git(checkout, "remote", "set-url", "origin", bare.as_uri())
        _git(checkout, "checkout", "-b", "feature-work")
        info_branch = updates.detect_install(root=checkout)
        self.assertEqual(info_branch["kind"], "dev")
        self.assertEqual(info_branch["branch"], "feature-work")
        self.assertFalse(info_branch["auto_safe"])
        self.assertIn("feature-work", info_branch["reason"])

        # Dirty working tree -> dev.
        _git(checkout, "checkout", "main")
        (checkout / "VERSION").write_text("0.9.9\n", encoding="utf-8")
        info_dirty = updates.detect_install(root=checkout)
        self.assertEqual(info_dirty["kind"], "dev")
        self.assertTrue(info_dirty["dirty"])
        self.assertFalse(info_dirty["auto_safe"])
        self.assertIn("dirty", info_dirty["reason"])

        # Non-git wheel installs.
        wheel_root = self.home / "wheel_pkg"
        wheel_root.mkdir()
        with (
            mock.patch.object(sys, "prefix", "/opt/uv/tools/tinderbox-cli"),
            mock.patch.object(sys, "executable", "/opt/uv/tools/tinderbox-cli/bin/python"),
        ):
            uv_info = updates.detect_install(root=wheel_root)
            self.assertEqual(uv_info["kind"], "uv")
            self.assertFalse(uv_info["auto_safe"])

        with (
            mock.patch.object(sys, "prefix", r"C:\tools\uv\tools\tinderbox-cli"),
            mock.patch.object(sys, "executable", r"C:\tools\uv\tools\tinderbox-cli\python.exe"),
        ):
            uv_win = updates.detect_install(root=wheel_root)
            self.assertEqual(uv_win["kind"], "uv")

        with (
            mock.patch.object(sys, "prefix", "/opt/pipx/venvs/tinderbox-cli"),
            mock.patch.object(sys, "executable", "/opt/pipx/venvs/tinderbox-cli/bin/python"),
        ):
            pipx_info = updates.detect_install(root=wheel_root)
            self.assertEqual(pipx_info["kind"], "pipx")
            self.assertFalse(pipx_info["auto_safe"])

        with (
            mock.patch.object(sys, "prefix", "/opt/venv"),
            mock.patch.object(sys, "executable", "/opt/venv/bin/python"),
        ):
            pip_info = updates.detect_install(root=wheel_root)
            self.assertEqual(pip_info["kind"], "pip")
            self.assertFalse(pip_info["auto_safe"])

    def test_current_version_git_and_wheel(self):
        _, checkout = _create_release_repos(self.home / "ver_repos")
        self.assertEqual(updates.current_version(root=checkout), "0.2.0")

        # Wheel directory uses max of installed-release.json and VERSION file.
        wheel = self.home / "wheel"
        wheel.mkdir()
        (wheel / "VERSION").write_text("0.2.0\n", encoding="utf-8")
        self.assertEqual(updates.current_version(root=wheel, state_dir=self.state_dir), "0.2.0")

        common.save(
            self.state_dir / "installed-release.json",
            {"version": "0.2.5", "tag": "v0.2.5"},
        )
        self.assertEqual(updates.current_version(root=wheel, state_dir=self.state_dir), "0.2.5")

        (wheel / "VERSION").write_text("0.3.0\n", encoding="utf-8")
        self.assertEqual(updates.current_version(root=wheel, state_dir=self.state_dir), "0.3.0")

    def test_apply_update_end_to_end_and_syncs_setup(self):
        _, checkout = _create_release_repos(self.home / "e2e")
        # Configure tinderbox with one harness so apply_update re-syncs skills + router.
        config.save_config(
            {
                "harnesses": ["claude"],
                "packs": {
                    "core_skills": True,
                    "workflow_plugin": True,
                    "upstream_skills": False,
                },
                "updates": {"mode": "notify"},
            },
            path=self.cfg_file,
        )

        srv = _MockReleaseServer(
            lambda _p, _h: (
                200,
                {
                    "tag_name": "v0.2.1",
                    "html_url": "https://github.com/FlintSH/tinderbox/releases/tag/v0.2.1",
                    "draft": False,
                    "prerelease": False,
                },
            )
        )
        self.addCleanup(srv.close)
        os.environ["TB_UPDATE_URL"] = srv.url

        # Check-only does not mutate checkout.
        chk = updates.apply_update(
            check_only=True, home=self.home, root=checkout, state_dir=self.state_dir
        )
        self.assertTrue(chk["ok"])
        self.assertEqual(chk["action"], "check")
        self.assertTrue(chk["update_available"])
        self.assertEqual(chk["current"], "0.2.0")
        self.assertEqual(chk["latest"], "0.2.1")

        # Dry-run previews without moving HEAD.
        dry = updates.apply_update(
            dry_run=True, home=self.home, root=checkout, state_dir=self.state_dir
        )
        self.assertTrue(dry["ok"])
        self.assertEqual(dry["action"], "dry-run")
        self.assertFalse(dry["updated"])
        self.assertEqual(updates.current_version(root=checkout), "0.2.0")

        # Real update checks out v0.2.1 and re-applies configured skills & router.
        res = updates.apply_update(
            home=self.home, root=checkout, state_dir=self.state_dir
        )
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["action"], "updated")
        self.assertTrue(res["updated"])
        self.assertTrue(res["synced_setup"])
        self.assertEqual(updates.current_version(root=checkout), "0.2.1")
        self.assertEqual((checkout / "VERSION").read_text(encoding="utf-8").strip(), "0.2.1")

        installed_skill = self.home / ".claude/skills/demo-skill/SKILL.md"
        self.assertTrue(installed_skill.exists())
        self.assertIn("Version 0.2.1", installed_skill.read_text(encoding="utf-8"))

        rules_file = self.home / ".claude/CLAUDE.md"
        self.assertTrue(rules_file.is_file())
        self.assertIn("# v0.2.1 core", rules_file.read_text(encoding="utf-8"))

        installed_meta = json.loads(
            (self.state_dir / "installed-release.json").read_text(encoding="utf-8")
        )
        self.assertEqual(installed_meta["version"], "0.2.1")

        # Re-running is now a clean no-op.
        noop = updates.apply_update(
            home=self.home, root=checkout, state_dir=self.state_dir
        )
        self.assertTrue(noop["ok"])
        self.assertEqual(noop["action"], "noop")
        self.assertFalse(noop["updated"])

    def test_apply_update_refuses_dirty_and_dev_checkout(self):
        _, checkout = _create_release_repos(self.home / "dirty_e2e")
        srv = _MockReleaseServer(
            lambda _p, _h: (
                200,
                {
                    "tag_name": "v0.2.1",
                    "html_url": "https://github.com/FlintSH/tinderbox/releases/tag/v0.2.1",
                    "draft": False,
                    "prerelease": False,
                },
            )
        )
        self.addCleanup(srv.close)
        os.environ["TB_UPDATE_URL"] = srv.url

        # Dirty working tree must not be clobbered.
        local_note = checkout / "VERSION"
        local_note.write_text("0.2.0-dirty\n", encoding="utf-8")
        res_dirty = updates.apply_update(
            home=self.home, root=checkout, state_dir=self.state_dir
        )
        self.assertTrue(res_dirty["ok"])
        self.assertEqual(res_dirty["action"], "skipped")
        self.assertFalse(res_dirty["updated"])
        self.assertIn("dirty", res_dirty["reason"])
        self.assertEqual(local_note.read_text(encoding="utf-8"), "0.2.0-dirty\n")

        # Clean feature branch must also be skipped safely.
        _git(checkout, "checkout", "--", "VERSION")
        _git(checkout, "checkout", "-b", "my-branch")
        res_branch = updates.apply_update(
            home=self.home, root=checkout, state_dir=self.state_dir
        )
        self.assertTrue(res_branch["ok"])
        self.assertEqual(res_branch["action"], "skipped")
        self.assertFalse(res_branch["updated"])
        self.assertIn("my-branch", res_branch["reason"])

    def test_apply_update_wheel_pip_and_uv(self):
        wheel = self.home / "wheel_only"
        wheel.mkdir()
        (wheel / "VERSION").write_text("0.2.0\n", encoding="utf-8")

        srv = _MockReleaseServer(
            lambda _p, _h: (
                200,
                {
                    "tag_name": "v0.2.1",
                    "html_url": "https://github.com/FlintSH/tinderbox/releases/tag/v0.2.1",
                    "draft": False,
                    "prerelease": False,
                },
            )
        )
        self.addCleanup(srv.close)
        os.environ["TB_UPDATE_URL"] = srv.url

        with (
            mock.patch.object(sys, "prefix", "/opt/venv"),
            mock.patch.object(sys, "executable", "/opt/venv/bin/python"),
        ):
            res_pip = updates.apply_update(
                home=self.home, root=wheel, state_dir=self.state_dir
            )
            self.assertTrue(res_pip["ok"])
            self.assertEqual(res_pip["action"], "manual")
            self.assertIn("pip install --upgrade", res_pip["command"])

        with (
            mock.patch.object(sys, "prefix", "/opt/uv/tools/tinderbox-cli"),
            mock.patch.object(sys, "executable", "/opt/uv/tools/tinderbox-cli/bin/python"),
        ):
            res_uv_dry = updates.apply_update(
                dry_run=True, home=self.home, root=wheel, state_dir=self.state_dir
            )
            self.assertEqual(res_uv_dry["action"], "dry-run")
            self.assertIn("uv tool install --force", res_uv_dry["commands"][0])

            res_uv_auto = updates.apply_update(
                auto=True, home=self.home, root=wheel, state_dir=self.state_dir
            )
            self.assertEqual(res_uv_auto["action"], "skipped")
            self.assertFalse(res_uv_auto["updated"])

    def test_post_command_hook_suppression_notify_and_auto_cooldown(self):
        _, checkout = _create_release_repos(self.home / "hook_repos")
        now = int(time.time())
        common.save(
            self.state_dir / "update-check.json",
            {
                "checked_at": now,
                "latest": "0.2.1",
                "tag": "v0.2.1",
                "url": "https://github.com/FlintSH/tinderbox/releases/tag/v0.2.1",
                "error": None,
            },
        )
        config.save_config(
            {
                "harnesses": ["claude"],
                "packs": {
                    "core_skills": True,
                    "workflow_plugin": False,
                    "upstream_skills": True,
                },
                "updates": {"mode": "notify"},
            },
            path=self.cfg_file,
        )

        # Suppressed when not pretty (JSON mode).
        self.assertIsNone(
            updates.post_command_hook(
                "doctor", pretty=False, home=self.home, root=checkout, state_dir=self.state_dir
            )
        )

        # Suppressed for internal/update commands.
        for suppressed_cmd in ("update", "setup", "skill", "decision", "telemetry"):
            self.assertIsNone(
                updates.post_command_hook(
                    suppressed_cmd,
                    pretty=True,
                    home=self.home,
                    root=checkout,
                    state_dir=self.state_dir,
                )
            )

        # Suppressed in agent environments.
        for var in ("T3CODE_THREAD_ID", "CLAUDECODE", "CODEX_THREAD_ID"):
            with mock.patch.dict(os.environ, {var: "active-session"}):
                self.assertIsNone(
                    updates.post_command_hook(
                        "doctor",
                        pretty=True,
                        home=self.home,
                        root=checkout,
                        state_dir=self.state_dir,
                    )
                )

        # Suppressed by TB_NO_UPDATE_CHECK=1 and CI=1.
        for var in ("TB_NO_UPDATE_CHECK", "CI"):
            with mock.patch.dict(os.environ, {var: "1"}):
                self.assertIsNone(
                    updates.post_command_hook(
                        "doctor",
                        pretty=True,
                        home=self.home,
                        root=checkout,
                        state_dir=self.state_dir,
                    )
                )

        # Suppressed when mode == "off".
        config.save_config({"updates": {"mode": "off"}}, path=self.cfg_file)
        self.assertIsNone(
            updates.post_command_hook(
                "doctor", pretty=True, home=self.home, root=checkout, state_dir=self.state_dir
            )
        )

        # Notify mode emits a styled 1-line hint.
        config.save_config(
            {
                "harnesses": ["claude"],
                "packs": {
                    "core_skills": True,
                    "workflow_plugin": False,
                    "upstream_skills": True,
                },
                "updates": {"mode": "notify"},
            },
            path=self.cfg_file,
        )
        msg = updates.post_command_hook(
            "doctor", pretty=True, home=self.home, root=checkout, state_dir=self.state_dir
        )
        self.assertIsNotNone(msg)
        plain = theme.strip_ansi(msg)
        self.assertIn("update available: v0.2.0 -> v0.2.1 (run tb update)", plain)

        # Auto mode: when tag is missing on origin, records cooldown and falls back to hint.
        config.save_config(
            {
                "harnesses": ["claude"],
                "packs": {
                    "core_skills": True,
                    "workflow_plugin": False,
                    "upstream_skills": True,
                },
                "updates": {"mode": "auto"},
            },
            path=self.cfg_file,
        )
        common.save(
            self.state_dir / "update-check.json",
            {
                "checked_at": now,
                "latest": "0.9.9",
                "tag": "v0.9.9",
                "url": "https://github.com/FlintSH/tinderbox/releases/tag/v0.9.9",
                "error": None,
            },
        )
        fallback_msg = updates.post_command_hook(
            "doctor", pretty=True, home=self.home, root=checkout, state_dir=self.state_dir
        )
        self.assertIn("update available: v0.2.0 -> v0.9.9", theme.strip_ansi(fallback_msg))
        cache_after_fail = json.loads(
            (self.state_dir / "update-check.json").read_text(encoding="utf-8")
        )
        self.assertIn("last_auto_attempt", cache_after_fail)

        # Within cooldown, apply_update must NOT be retried.
        with mock.patch.object(updates, "apply_update") as mocked_apply:
            cooldown_msg = updates.post_command_hook(
                "doctor", pretty=True, home=self.home, root=checkout, state_dir=self.state_dir
            )
            mocked_apply.assert_not_called()
            self.assertIn("update available: v0.2.0 -> v0.9.9", theme.strip_ansi(cooldown_msg))

        # Past cooldown with valid tag v0.2.1: auto-updates cleanly and preserves upstream_skills=True!
        common.save(
            self.state_dir / "update-check.json",
            {
                "checked_at": now,
                "latest": "0.2.1",
                "tag": "v0.2.1",
                "url": "https://github.com/FlintSH/tinderbox/releases/tag/v0.2.1",
                "error": None,
                "last_auto_attempt": now - updates.AUTO_COOLDOWN - 10,
            },
        )
        ok_msg = updates.post_command_hook(
            "doctor", pretty=True, home=self.home, root=checkout, state_dir=self.state_dir
        )
        self.assertIsNotNone(ok_msg)
        self.assertIn("updated tinderbox v0.2.0 -> v0.2.1", theme.strip_ansi(ok_msg))
        self.assertEqual(updates.current_version(root=checkout), "0.2.1")
        # User's upstream_skills preference was not overwritten by fast auto-update sync.
        self.assertTrue(config.load(self.cfg_file)["packs"]["upstream_skills"])

    def test_spawn_background_check_and_cli_register(self):
        srv = _MockReleaseServer(
            lambda _p, _h: (
                200,
                {
                    "tag_name": "v0.3.5",
                    "html_url": "https://github.com/FlintSH/tinderbox/releases/tag/v0.3.5",
                    "draft": False,
                    "prerelease": False,
                },
            )
        )
        self.addCleanup(srv.close)
        os.environ["TB_UPDATE_URL"] = srv.url

        # Suppressed in agent env.
        with mock.patch.dict(os.environ, {"CLAUDECODE": "1"}):
            self.assertFalse(updates.spawn_background_check(state_dir=self.state_dir))

        # Spawns detached child and writes update-check.json.
        self.assertTrue(updates.spawn_background_check(state_dir=self.state_dir))
        cache_file = self.state_dir / "update-check.json"
        deadline = time.time() + 5.0
        while time.time() < deadline and not cache_file.is_file():
            time.sleep(0.05)
        self.assertTrue(cache_file.is_file(), "background check did not write cache")
        for proc in list(updates._BG_PROCS):
            proc.wait(timeout=2)
        updates._BG_PROCS.clear()
        data = json.loads(cache_file.read_text(encoding="utf-8"))
        self.assertEqual(data["latest"], "0.3.5")

        # Parser registration + run(--background-check).
        parser = argparse.ArgumentParser()
        updates.register(parser)
        args = parser.parse_args(["--background-check"])
        out = updates.run(args)
        self.assertEqual(out, {"ok": True, "checked": True})


if __name__ == "__main__":
    unittest.main()
