import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

try:
    import tomllib
except ImportError:  # pragma: no cover - Python 3.10 fallback
    tomllib = None

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "cli"))
import common  # noqa: E402


def _git_env(extra=None):
    env = dict(
        os.environ,
        GIT_AUTHOR_NAME="Release Bot",
        GIT_AUTHOR_EMAIL="release@example.com",
        GIT_COMMITTER_NAME="Release Bot",
        GIT_COMMITTER_EMAIL="release@example.com",
        GIT_CONFIG_NOSYSTEM="1",
        TINDERBOX_OFFLINE="1",
    )
    for key in (
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_INDEX_FILE",
        "TINDERBOX_BUMP",
        "TINDERBOX_BRANCH",
        "TINDERBOX_ROOT",
    ):
        env.pop(key, None)
    if extra:
        env.update(extra)
    return env


class VersionAndPackagingTest(unittest.TestCase):
    def test_root_version_file_and_read_version(self):
        version_file = ROOT / "VERSION"
        self.assertTrue(version_file.is_file(), "root VERSION file missing")
        raw = version_file.read_text(encoding="utf-8")
        self.assertEqual(raw, f"{raw.strip()}\n")
        self.assertRegex(raw.strip(), r"^\d+\.\d+\.\d+$")

        self.assertEqual(common.read_version(), raw.strip())
        self.assertEqual(common.VERSION, raw.strip())

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            self.assertEqual(common.read_version(td_path), "0.2.0")
            (td_path / "VERSION").write_text("  1.4.2 \n", encoding="utf-8")
            self.assertEqual(common.read_version(td_path), "1.4.2")
            (td_path / "VERSION").write_text("   \n", encoding="utf-8")
            self.assertEqual(common.read_version(td_path), "0.2.0")

    def test_pyproject_dynamic_version_and_wheel_data(self):
        text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        if tomllib is not None:
            data = tomllib.loads(text)
            self.assertNotIn("version", data["project"])
            self.assertIn("version", data["project"].get("dynamic", []))
            self.assertEqual(
                data["tool"]["setuptools"]["dynamic"]["version"],
                {"file": ["VERSION"]},
            )
            self.assertIn(
                "VERSION",
                data["tool"]["setuptools"]["package-data"]["tinderbox_cli._data"],
            )
        else:
            self.assertIn('dynamic = ["version"]', text)
            self.assertIn('version = {file = ["VERSION"]}', text)
            self.assertIn('"VERSION"', text)

        if importlib.util.find_spec("setuptools") is None or shutil.which("pip") is None:
            return

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            src = td_path / "src"
            for name in (
                "cli",
                "skills",
                "plugins",
                "router",
                "upstream",
                "profiles",
                "lessons",
                "bin",
                ".claude-plugin",
                ".agents",
            ):
                shutil.copytree(ROOT / name, src / name)
            for fname in ("pyproject.toml", "README.md", "LICENSE", "VERSION"):
                shutil.copy2(ROOT / fname, src / fname)

            venv = td_path / "venv"
            subprocess.run(
                [sys.executable, "-m", "venv", "--system-site-packages", str(venv)],
                check=True,
                capture_output=True,
            )
            pip_bin = venv / "bin/pip"
            if not pip_bin.exists():
                return

            wheel_dir = td_path / "wheels"
            wheel_dir.mkdir()
            built = subprocess.run(
                [
                    str(pip_bin),
                    "wheel",
                    "--no-build-isolation",
                    "--no-deps",
                    "-w",
                    str(wheel_dir),
                    str(src),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            expected_ver = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
            wheels = list(wheel_dir.glob(f"tinderbox_cli-{expected_ver}-*.whl"))
            self.assertEqual(len(wheels), 1, f"expected wheel for {expected_ver}, got {list(wheel_dir.iterdir())}")

            inst = subprocess.run(
                [str(pip_bin), "install", "--no-deps", str(wheels[0])],
                capture_output=True,
                text=True,
            )
            self.assertEqual(inst.returncode, 0, inst.stdout + inst.stderr)
            shutil.rmtree(src)
            shutil.rmtree(wheel_dir)

            site_pkgs = next((venv / "lib").glob("python*/site-packages"))
            pkg_version = site_pkgs / "tinderbox_cli/_data/VERSION"
            self.assertTrue(pkg_version.is_file(), "VERSION missing from wheel _data")
            self.assertEqual(pkg_version.read_text(encoding="utf-8").strip(), expected_ver)

            py_bin = venv / "bin/python"
            out = subprocess.run(
                [str(py_bin), "-c", "from tinderbox_cli import common; print(common.VERSION)"],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertEqual(out.stdout.strip(), expected_ver)


class ReleaseScriptTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.origin = self.base / "origin.git"
        self.repo = self.base / "work"
        self.env = _git_env()

        subprocess.run(["git", "init", "--bare", str(self.origin)], check=True, capture_output=True, env=self.env)
        subprocess.run(["git", "init", "-b", "main", str(self.repo)], check=True, capture_output=True, env=self.env)
        subprocess.run(
            ["git", "-C", str(self.repo), "remote", "add", "origin", str(self.origin)],
            check=True,
            capture_output=True,
            env=self.env,
        )

        scripts_dir = self.repo / "scripts"
        scripts_dir.mkdir(parents=True)
        shutil.copy2(ROOT / "scripts/release.sh", scripts_dir / "release.sh")
        (self.repo / "VERSION").write_text("0.2.0\n", encoding="utf-8")
        (self.repo / "README.md").write_text("initial\n", encoding="utf-8")
        self._commit_and_push("initial commit")

    def tearDown(self):
        self._tmp.cleanup()

    def _git(self, *args):
        return subprocess.run(
            ["git", "-C", str(self.repo), *args],
            check=True,
            capture_output=True,
            text=True,
            env=self.env,
        ).stdout.strip()

    def _commit_and_push(self, message, push=True):
        self._git("add", "-A")
        self._git("commit", "-m", message)
        if push:
            self._git("push", "-u", "origin", "main")
        return self._git("rev-parse", "HEAD")

    def _tag_and_push(self, tag, target="HEAD"):
        self._git("tag", tag, target)
        self._git("push", "origin", tag)

    def _run_release(self, *args, extra_env=None):
        env = _git_env(extra_env)
        return subprocess.run(
            ["bash", str(self.repo / "scripts/release.sh"), *args],
            capture_output=True,
            text=True,
            env=env,
        )

    def test_release_script_syntax(self):
        res = subprocess.run(
            ["bash", "-n", str(ROOT / "scripts/release.sh")],
            capture_output=True,
            text=True,
        )
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_ignores_calver_and_uses_version_file_for_first_semver(self):
        self._tag_and_push("v2026.12.19")
        (self.repo / "README.md").write_text("after calver\n", encoding="utf-8")
        sha = self._commit_and_push("polish docs")

        res = self._run_release("next-version", sha)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(res.stdout.strip(), "v0.2.0")

        st = self._run_release("status")
        self.assertEqual(st.returncode, 0, st.stderr)
        self.assertIn("version: v0.2.0", st.stdout)
        self.assertIn("previous: none", st.stdout)
        self.assertIn("bump: initial", st.stdout)

    def test_ordinary_commit_bumps_patch(self):
        self._tag_and_push("v0.2.0")
        (self.repo / "README.md").write_text("bugfix\n", encoding="utf-8")
        sha = self._commit_and_push("fix typo")

        res = self._run_release("next-version", sha)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(res.stdout.strip(), "v0.2.1")

        st = self._run_release("status")
        self.assertEqual(st.returncode, 0, st.stderr)
        self.assertIn("version: v0.2.1", st.stdout)
        self.assertIn("previous: v0.2.0", st.stdout)
        self.assertIn("bump: patch", st.stdout)

    def test_minor_commit_tag_bumps_minor(self):
        self._tag_and_push("v0.2.0")
        (self.repo / "README.md").write_text("feature\n", encoding="utf-8")
        sha = self._commit_and_push("add new flag [MINOR]")

        res = self._run_release("next-version", sha)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(res.stdout.strip(), "v0.3.0")

        st = self._run_release("status")
        self.assertEqual(st.returncode, 0, st.stderr)
        self.assertIn("bump: minor", st.stdout)

    def test_new_skill_file_bumps_minor(self):
        self._tag_and_push("v0.2.0")
        skill_dir = self.repo / "skills/new-skill"
        skill_dir.mkdir(parents=True)
        (skill_dir / "SKILL.md").write_text("---\nname: new-skill\ndescription: demo\n---\n", encoding="utf-8")
        sha = self._commit_and_push("add new skill")

        res = self._run_release("next-version", sha)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(res.stdout.strip(), "v0.3.0")

        # Also check plugins/*/skills/*/SKILL.md
        self._tag_and_push("v0.3.0", sha)
        plugin_skill = self.repo / "plugins/demo/skills/extra/SKILL.md"
        plugin_skill.parent.mkdir(parents=True)
        plugin_skill.write_text("---\nname: extra\ndescription: demo\n---\n", encoding="utf-8")
        sha2 = self._commit_and_push("add plugin skill")

        res2 = self._run_release("next-version", sha2)
        self.assertEqual(res2.returncode, 0, res2.stderr)
        self.assertEqual(res2.stdout.strip(), "v0.4.0")

    def test_explicit_version_file_bump(self):
        self._tag_and_push("v0.2.0")
        (self.repo / "VERSION").write_text("1.0.0\n", encoding="utf-8")
        sha = self._commit_and_push("prepare 1.0.0")

        res = self._run_release("next-version", sha)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(res.stdout.strip(), "v1.0.0")

        st = self._run_release("status")
        self.assertEqual(st.returncode, 0, st.stderr)
        self.assertIn("bump: version-file", st.stdout)

    def test_already_released_exits_3(self):
        sha = self._git("rev-parse", "HEAD")
        self._tag_and_push("v0.2.0", sha)

        res = self._run_release("next-version", sha)
        self.assertEqual(res.returncode, 3, res.stdout + res.stderr)
        self.assertIn("nothing new", res.stderr)

        st = self._run_release("status")
        self.assertEqual(st.returncode, 3, st.stdout + st.stderr)
        self.assertIn("nothing new", st.stdout)

    def test_numeric_semver_sorting_and_env_override(self):
        self._tag_and_push("v0.2.9")
        (self.repo / "README.md").write_text("ten\n", encoding="utf-8")
        sha10 = self._commit_and_push("bump ten")
        self._tag_and_push("v0.2.10", sha10)

        (self.repo / "README.md").write_text("eleven\n", encoding="utf-8")
        sha11 = self._commit_and_push("bump eleven")

        res = self._run_release("next-version", sha11)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(res.stdout.strip(), "v0.2.11")

        res_major = self._run_release("next-version", sha11, extra_env={"TINDERBOX_BUMP": "major"})
        self.assertEqual(res_major.returncode, 0, res_major.stderr)
        self.assertEqual(res_major.stdout.strip(), "v1.0.0")

    def test_publish_safety_checks_and_dry_run(self):
        self._tag_and_push("v0.2.0")
        head_released = self._git("rev-parse", "HEAD")

        # Refuses already released SHA
        res_dup = self._run_release("publish", head_released, "--auto-notes", "--dry-run")
        self.assertNotEqual(res_dup.returncode, 0)
        self.assertIn("already in v0.2.0", res_dup.stderr)

        # Unpushed commit is refused
        (self.repo / "README.md").write_text("local only\n", encoding="utf-8")
        local_sha = self._commit_and_push("unpushed commit", push=False)
        res_unpushed = self._run_release("publish", local_sha, "--auto-notes", "--dry-run")
        self.assertNotEqual(res_unpushed.returncode, 0)
        self.assertIn("not on origin/main", res_unpushed.stderr)

        # Push and verify --auto-notes --dry-run and notes safety checks
        self._git("push", "origin", "main")
        res_auto = self._run_release("publish", local_sha, "--auto-notes", "--dry-run")
        self.assertEqual(res_auto.returncode, 0, res_auto.stderr)
        self.assertIn("--generate-notes", res_auto.stdout)
        self.assertIn("released v0.2.1", res_auto.stdout)

        # Notes file with secret is rejected
        secret_notes = self.base / "secret.md"
        secret_notes.write_text("- leaked ghp_" + "A" * 35 + "\n", encoding="utf-8")
        res_sec = self._run_release("publish", local_sha, str(secret_notes), "--dry-run")
        self.assertNotEqual(res_sec.returncode, 0)
        self.assertIn("secret", res_sec.stderr)

        # Valid notes file with em dash is accepted in dry-run
        ok_notes = self.base / "notes.md"
        ok_notes.write_text("- tighten flow \u2014 works cleanly\n", encoding="utf-8")
        res_ok = self._run_release("publish", local_sha, str(ok_notes), "--dry-run")
        self.assertEqual(res_ok.returncode, 0, res_ok.stderr)
        self.assertIn("released v0.2.1", res_ok.stdout)


class ReleaseWorkflowTest(unittest.TestCase):
    def test_release_workflow_parses_and_checks_contract(self):
        wf = ROOT / ".github/workflows/release.yml"
        self.assertTrue(wf.is_file(), ".github/workflows/release.yml missing")
        text = wf.read_text(encoding="utf-8")
        self.assertNotIn("\u2014", text)

        for token in (
            "bin/tb verify",
            "scripts/release.sh next-version",
            "scripts/release.sh publish",
            "--auto-notes",
            "[skip release]",
            "TINDERBOX_RELEASE_WEBHOOK",
            "release-main",
            "cancel-in-progress: false",
            "fetch-depth: 0",
            "commits/$GITHUB_SHA/pulls",
        ):
            self.assertIn(token, text, f"missing {token} in release.yml")

        if yaml is not None:
            data = yaml.safe_load(text)
            on_block = data.get("on", data.get(True))
            self.assertIsInstance(on_block, dict)
            self.assertEqual(on_block["push"]["branches"], ["main"])
            bump_input = on_block["workflow_dispatch"]["inputs"]["bump"]
            self.assertEqual(bump_input["options"], ["auto", "patch", "minor", "major"])
            self.assertEqual(data["permissions"]["contents"], "write")
            self.assertEqual(data["permissions"]["pull-requests"], "read")
            self.assertEqual(data["concurrency"]["group"], "release-main")
            self.assertFalse(data["concurrency"]["cancel-in-progress"])
            self.assertIn("verify", data["jobs"])
            self.assertIn("release", data["jobs"])
            self.assertEqual(data["jobs"]["release"]["needs"], "verify")


if __name__ == "__main__":
    unittest.main()
