import importlib.util
import json
import os
import re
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

ROOT = Path(__file__).resolve().parents[1]


def _git_ref(repo: Path) -> str:
    p = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--abbrev-ref", "HEAD"],
        capture_output=True,
        text=True,
    )
    ref = p.stdout.strip()
    if p.returncode == 0 and ref and ref != "HEAD":
        return ref
    p2 = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    )
    return p2.stdout.strip()


def _clean_env(home: Path, extra=None) -> dict:
    env = dict(
        os.environ,
        HOME=str(home),
        USERPROFILE=str(home),
        GIT_CONFIG_NOSYSTEM="1",
    )
    for k in (
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_INDEX_FILE",
        "TINDERBOX_REPO",
        "TINDERBOX_REF",
        "TINDERBOX_INSTALL_DIR",
        "TINDERBOX_BIN_DIR",
        "TINDERBOX_NO_SETUP",
        "TINDERBOX_DATABASE_URL",
        "TINDERBOX_NO_MODIFY_PATH",
        "XDG_CONFIG_HOME",
        "ZDOTDIR",
        "T3CODE_THREAD_ID",
        "OPENCODE_SESSION_ID",
    ):
        env.pop(k, None)
    if extra:
        env.update(extra)
    return env


class InstallersTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = Path(self._tmp.name)
        self.base_env = _clean_env(self.home)

    def tearDown(self):
        self._tmp.cleanup()

    def test_install_sh_posix_syntax(self):
        script = ROOT / "install.sh"
        self.assertTrue(script.is_file(), "root install.sh missing")
        self.assertTrue(os.access(script, os.X_OK), "install.sh should be executable")

        res = subprocess.run(["sh", "-n", str(script)], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stderr)

        dash = shutil.which("dash")
        if dash:
            res_dash = subprocess.run([dash, "-n", str(script)], capture_output=True, text=True)
            self.assertEqual(res_dash.returncode, 0, res_dash.stderr)

        help_res = subprocess.run(["sh", str(script), "--help"], capture_output=True, text=True)
        self.assertEqual(help_res.returncode, 0, help_res.stderr)
        self.assertIn("--no-setup", help_res.stdout)
        self.assertIn("--defaults", help_res.stdout)
        self.assertIn("--dir", help_res.stdout)
        self.assertIn("--bin-dir", help_res.stdout)

    def test_scripts_install_sh_syntax_and_setup_flag(self):
        script = ROOT / "scripts/install.sh"
        res = subprocess.run(["bash", "-n", str(script)], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stderr)

        help_res = subprocess.run(["bash", str(script), "--help"], capture_output=True, text=True)
        self.assertEqual(help_res.returncode, 0, help_res.stderr)
        self.assertIn("--setup", help_res.stdout)
        self.assertIn("tb setup", help_res.stdout)

        dry = subprocess.run(
            ["bash", str(script), "--setup", "--dry-run"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(dry.returncode, 0, dry.stdout + dry.stderr)
        self.assertIn("bin/tb setup", dry.stdout)

    def test_install_sh_end_to_end_sandbox(self):
        home = self.home
        ref = _git_ref(ROOT)
        env = _clean_env(
            home,
            {
                "TINDERBOX_REPO": f"file://{ROOT}",
                "TINDERBOX_REF": ref,
                "TINDERBOX_NO_SETUP": "1",
                "NO_COLOR": "1",
            },
        )
        res = subprocess.run(
            ["sh", str(ROOT / "install.sh")],
            capture_output=True,
            text=True,
            env=env,
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

        install_dir = home / ".local/share/tinderbox/repo"
        tb_link = home / ".local/bin/tb"
        self.assertTrue((install_dir / ".git").is_dir())
        self.assertTrue(tb_link.is_symlink())
        self.assertEqual(os.readlink(tb_link), str(install_dir / "bin/tb"))

        help_run = subprocess.run(
            [str(tb_link), "--help"],
            capture_output=True,
            text=True,
            env=env,
        )
        self.assertEqual(help_run.returncode, 0, help_run.stdout + help_run.stderr)

        learn_run = subprocess.run(
            [str(tb_link), "learn", "list"],
            capture_output=True,
            text=True,
            env=env,
            cwd=home,
        )
        self.assertEqual(learn_run.returncode, 0, learn_run.stdout + learn_run.stderr)
        self.assertEqual(json.loads(learn_run.stdout), [])

        # Re-run on clean existing checkout -> updates cleanly
        res2 = subprocess.run(
            ["sh", str(ROOT / "install.sh"), "--no-setup"],
            capture_output=True,
            text=True,
            env=env,
        )
        self.assertEqual(res2.returncode, 0, res2.stdout + res2.stderr)
        self.assertIn("[ok]   updated", res2.stdout)

        # Dirty checkout -> kept untouched, never clobbered
        marker = install_dir / "local-untracked.txt"
        marker.write_text("keep me\n")
        res3 = subprocess.run(
            ["sh", str(ROOT / "install.sh"), "--no-setup"],
            capture_output=True,
            text=True,
            env=env,
        )
        self.assertEqual(res3.returncode, 0, res3.stdout + res3.stderr)
        self.assertTrue(marker.exists())
        self.assertEqual(marker.read_text(), "keep me\n")

    def test_install_sh_backs_up_non_git_dir_and_custom_flags(self):
        home = self.home
        custom_dir = home / "my-tb"
        custom_bin = home / "my-bin"
        custom_dir.mkdir()
        (custom_dir / "precious.txt").write_text("do not delete\n")

        env = _clean_env(
            home,
            {
                "TINDERBOX_REPO": f"file://{ROOT}",
                "TINDERBOX_REF": _git_ref(ROOT),
                "NO_COLOR": "1",
                "SHELL": "/bin/zsh",
            },
        )
        res = subprocess.run(
            [
                "sh",
                str(ROOT / "install.sh"),
                "--dir",
                str(custom_dir),
                "--bin-dir",
                str(custom_bin),
                "--no-setup",
                "--no-modify-path",
            ],
            capture_output=True,
            text=True,
            env=env,
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertTrue((custom_dir / ".git").is_dir())
        self.assertTrue((custom_bin / "tb").is_symlink())
        self.assertIn("~/.zshenv", res.stdout)

        backups = list(home.glob("my-tb.bak.*"))
        self.assertEqual(len(backups), 1, f"expected backup dir, got {backups}")
        self.assertEqual((backups[0] / "precious.txt").read_text(), "do not delete\n")

    def test_install_sh_relative_dir_with_trailing_slash(self):
        home = self.home
        work = home / "work"
        work.mkdir()
        existing = work / "tb-dir"
        existing.mkdir()
        (existing / "keep.txt").write_text("preserved\n")

        env = _clean_env(
            home,
            {
                "TINDERBOX_REPO": f"file://{ROOT}",
                "TINDERBOX_REF": _git_ref(ROOT),
                "NO_COLOR": "1",
            },
        )
        res = subprocess.run(
            [
                "sh",
                str(ROOT / "install.sh"),
                "--dir",
                "./tb-dir/",
                "--bin-dir",
                "./tb-bin/",
                "--no-setup",
            ],
            capture_output=True,
            text=True,
            env=env,
            cwd=work,
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

        expected_dir = (work / "tb-dir").resolve()
        expected_bin = (work / "tb-bin").resolve()
        tb_link = expected_bin / "tb"

        self.assertTrue((expected_dir / ".git").is_dir())
        self.assertTrue(tb_link.is_symlink())
        target = os.readlink(tb_link)
        self.assertTrue(os.path.isabs(target), f"symlink should be absolute, got {target}")
        self.assertEqual(target, str(expected_dir / "bin/tb"))

        # Backup must be sibling of tb-dir, never inside tb-dir
        backups = list(work.glob("tb-dir.bak.*"))
        self.assertEqual(len(backups), 1, f"expected sibling backup, got {backups}")
        self.assertEqual((backups[0] / "keep.txt").read_text(), "preserved\n")

        # Symlink works from a completely different working directory
        help_run = subprocess.run(
            [str(tb_link), "--help"],
            capture_output=True,
            text=True,
            env=env,
            cwd=home,
        )
        self.assertEqual(help_run.returncode, 0, help_run.stdout + help_run.stderr)

    def test_install_sh_wrong_origin_guard(self):
        home = self.home
        other_repo = home / "other-origin"
        other_repo.mkdir()
        git_env = _clean_env(
            home,
            {
                "GIT_AUTHOR_NAME": "Test",
                "GIT_AUTHOR_EMAIL": "test@example.com",
                "GIT_COMMITTER_NAME": "Test",
                "GIT_COMMITTER_EMAIL": "test@example.com",
            },
        )
        subprocess.run(["git", "init", str(other_repo)], check=True, capture_output=True, env=git_env)
        subprocess.run(
            ["git", "-C", str(other_repo), "remote", "add", "origin", "https://user:secret_tok@example.com/other/repo.git"],
            check=True,
            capture_output=True,
            env=git_env,
        )
        (other_repo / "sentinel.txt").write_text("mine\n")
        subprocess.run(["git", "-C", str(other_repo), "add", "sentinel.txt"], check=True, capture_output=True, env=git_env)
        subprocess.run(
            ["git", "-C", str(other_repo), "commit", "-m", "init"],
            check=True,
            capture_output=True,
            env=git_env,
        )
        head_before = subprocess.run(
            ["git", "-C", str(other_repo), "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
            env=git_env,
        ).stdout.strip()

        env = _clean_env(
            home,
            {
                "TINDERBOX_REPO": f"file://{ROOT}",
                "TINDERBOX_REF": _git_ref(ROOT),
                "NO_COLOR": "1",
            },
        )
        res = subprocess.run(
            ["sh", str(ROOT / "install.sh"), "--dir", str(other_repo), "--no-setup"],
            capture_output=True,
            text=True,
            env=env,
        )
        # Aborts on mismatched origin and neither pulls nor links/executes it; redacts credentials
        self.assertNotEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("[err]", res.stderr)
        self.assertIn("different origin", res.stderr)
        self.assertNotIn("secret_tok", res.stdout + res.stderr)
        self.assertNotIn("[ok]   updated", res.stdout)
        self.assertFalse((home / ".local/bin/tb").exists())
        head_after = subprocess.run(
            ["git", "-C", str(other_repo), "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
            env=git_env,
        ).stdout.strip()
        self.assertEqual(head_before, head_after)
        self.assertEqual((other_repo / "sentinel.txt").read_text(), "mine\n")

        # Linked worktree (.git file, not dir) with mismatched origin also aborts instead of backing up
        linked_wt = home / "other-worktree"
        subprocess.run(
            ["git", "-C", str(other_repo), "worktree", "add", "-b", "wt-branch", str(linked_wt)],
            check=True,
            capture_output=True,
            env=git_env,
        )
        self.assertTrue((linked_wt / ".git").is_file())
        res_wt = subprocess.run(
            ["sh", str(ROOT / "install.sh"), "--dir", str(linked_wt), "--no-setup"],
            capture_output=True,
            text=True,
            env=env,
        )
        self.assertNotEqual(res_wt.returncode, 0, res_wt.stdout + res_wt.stderr)
        self.assertIn("different origin", res_wt.stderr)
        self.assertNotIn("secret_tok", res_wt.stdout + res_wt.stderr)
        self.assertTrue((linked_wt / ".git").is_file())
        self.assertEqual(list(home.glob("other-worktree.bak.*")), [])

    def test_install_sh_piped_non_interactive_skips_setup(self):
        home = self.home
        env = _clean_env(
            home,
            {
                "TINDERBOX_REPO": f"file://{ROOT}",
                "TINDERBOX_REF": _git_ref(ROOT),
                "NO_COLOR": "1",
            },
        )
        res = subprocess.run(
            ["sh"],
            input=(ROOT / "install.sh").read_text(encoding="utf-8"),
            capture_output=True,
            text=True,
            env=env,
            start_new_session=True,
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("non-interactive", res.stdout)
        self.assertIn("setup --defaults", res.stdout)
        self.assertTrue((home / ".local/bin/tb").is_symlink())

    def test_install_sh_piped_stdout_skips_dev_tty_setup(self):
        home = self.home
        env = _clean_env(
            home,
            {
                "TINDERBOX_REPO": f"file://{ROOT}",
                "TINDERBOX_REF": _git_ref(ROOT),
                "NO_COLOR": "1",
            },
        )
        # Even when stdin is a real PTY (so [ -t 0 ] is true and /dev/tty exists),
        # piped stdout must skip interactive setup instead of hanging on prompts.
        master_fd, slave_fd = os.openpty()
        try:
            res = subprocess.run(
                ["sh", str(ROOT / "install.sh")],
                stdin=slave_fd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=env,
                timeout=30,
            )
        finally:
            os.close(master_fd)
            os.close(slave_fd)

        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("non-interactive", res.stdout)
        self.assertIn("setup --defaults", res.stdout)

        script_text = (ROOT / "install.sh").read_text(encoding="utf-8")
        self.assertIn("[ -t 1 ] && ( : </dev/tty && : >/dev/tty )", script_text)
        self.assertIn('export TINDERBOX_BIN_DIR="$BIN_DIR"', script_text)

    def test_install_ps1_structure_and_syntax(self):
        ps1 = ROOT / "install.ps1"
        self.assertTrue(ps1.is_file(), "root install.ps1 missing")
        raw = ps1.read_bytes()
        self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), "install.ps1 should not have a UTF-8 BOM")
        self.assertNotIn(b"\r\n", raw, "install.ps1 should use LF line endings in git")
        text = raw.decode("utf-8")

        # Keep compatible with Windows PowerShell 5.1 (no PS7-only `e escape)
        self.assertNotIn("`e", text)

        # Never create tb.ps1 shim (breaks under Windows Restricted ExecutionPolicy)
        self.assertNotIn("tb.ps1", text)

        # Never capture Invoke-TinderboxInstall stdout into $rc (breaks interactive setup & -Help)
        self.assertNotRegex(text, r"\$rc\s*=\s*Invoke-TinderboxInstall")

        for token in (
            "[switch]$NoSetup",
            "[switch]$Defaults",
            "TINDERBOX_REPO",
            "TINDERBOX_REF",
            "TINDERBOX_INSTALL_DIR",
            "TINDERBOX_BIN_DIR",
            "TINDERBOX_NO_SETUP",
            "tb.cmd",
            "Test-Path $targetCmd",
            "DoNotExpandEnvironmentNames",
            "ExpandString",
            "Invoke-Git",
            "PSNativeCommandUseErrorActionPreference",
            "IsInputRedirected",
            "IsOutputRedirected",
            "winget install Git.Git",
            "winget install Python.Python.3.12",
            "SupportsVirtualTerminal",
            "NO_COLOR",
        ):
            self.assertIn(token, text, f"missing {token} in install.ps1")

        self.assertEqual(text.count("{"), text.count("}"), "unbalanced braces in install.ps1")
        self.assertEqual(text.count("("), text.count(")"), "unbalanced parens in install.ps1")

        pwsh = shutil.which("pwsh")
        if pwsh:
            parse_cmd = (
                "$e = $null; "
                f"[void][System.Management.Automation.Language.Parser]::ParseFile('{ps1}', [ref]$null, [ref]$e); "
                "if ($e -and $e.Count -gt 0) { $e | ForEach-Object { Write-Error $_.Message }; exit 1 }"
            )
            res = subprocess.run([pwsh, "-NoProfile", "-Command", parse_cmd], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

    def test_bin_tb_cmd(self):
        cmd = ROOT / "bin/tb.cmd"
        self.assertTrue(cmd.is_file(), "bin/tb.cmd missing")
        text = cmd.read_text(encoding="utf-8")
        self.assertIn("%~dp0tb", text)
        self.assertIn("py -3", text)
        self.assertIn("python", text)
        self.assertIn("python3", text)
        self.assertIn("%*", text)
        self.assertIn(":use_py", text)
        self.assertIn(":use_python", text)
        self.assertIn(":use_python3", text)
        # Never expand %ERRORLEVEL% inside a parenthesized block (cmd.exe parse-time bug)
        self.assertNotRegex(text, r"\([^)]*exit\s+/b\s+%ERRORLEVEL%[^)]*\)")
        self.assertNotRegex(text, r"if\s+%ERRORLEVEL%==0\s*\(")

    def test_pyproject_toml_and_packaging(self):
        pyproject = ROOT / "pyproject.toml"
        self.assertTrue(pyproject.is_file(), "pyproject.toml missing")
        entry = ROOT / "cli/_entry.py"
        self.assertTrue(entry.is_file(), "cli/_entry.py missing")

        text = pyproject.read_text(encoding="utf-8")
        if tomllib is not None:
            data = tomllib.loads(text)
            self.assertEqual(data["build-system"]["build-backend"], "setuptools.build_meta")
            proj = data["project"]
            self.assertEqual(proj["name"], "tinderbox-cli")
            self.assertIn("version", proj.get("dynamic", []))
            self.assertEqual(
                data["tool"]["setuptools"]["dynamic"]["version"]["file"],
                ["VERSION"],
            )
            self.assertEqual((ROOT / "VERSION").read_text(encoding="utf-8").strip(), "0.2.0")
            self.assertEqual(proj["requires-python"], ">=3.10")
            self.assertEqual(proj["dependencies"], [])
            self.assertIn("postgres", proj["optional-dependencies"])
            self.assertTrue(
                any("psycopg[binary]" in dep for dep in proj["optional-dependencies"]["postgres"])
            )
            self.assertEqual(proj["scripts"]["tb"], "tinderbox_cli._entry:main")
        else:
            self.assertIn('name = "tinderbox-cli"', text)
            self.assertIn('tb = "tinderbox_cli._entry:main"', text)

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
            wheels = list(wheel_dir.glob("tinderbox_cli-*.whl"))
            self.assertEqual(len(wheels), 1, f"expected built wheel, got {wheels}")

            inst = subprocess.run(
                [str(pip_bin), "install", "--no-deps", str(wheels[0])],
                capture_output=True,
                text=True,
            )
            self.assertEqual(inst.returncode, 0, inst.stdout + inst.stderr)

            # Delete build/source copy so all commands run strictly from the installed wheel
            shutil.rmtree(src)
            shutil.rmtree(wheel_dir)

            site_pkgs = next((venv / "lib").glob("python*/site-packages"))
            self.assertFalse((site_pkgs / "cli").exists(), "should not install top-level cli package")
            data_root = site_pkgs / "tinderbox_cli/_data"
            self.assertTrue((data_root / "skills/learn/SKILL.md").is_file())
            self.assertTrue((data_root / "plugins/tinderbox/.claude-plugin/plugin.json").is_file())
            self.assertTrue((data_root / "plugins/tinderbox/.codex-plugin/plugin.json").is_file())
            self.assertTrue((data_root / ".claude-plugin/marketplace.json").is_file())
            self.assertTrue((data_root / ".agents/plugins/marketplace.json").is_file())
            self.assertTrue((data_root / "router/core.md").is_file())
            self.assertTrue((data_root / "upstream/sources.json").is_file())
            self.assertTrue((data_root / "profiles/portfolio.json").is_file())
            self.assertTrue((data_root / "lessons/registry.json").is_file())

            tb_bin = venv / "bin/tb"
            self.assertTrue(tb_bin.exists())
            wheel_home = td_path / "home"
            wheel_home.mkdir()
            wheel_env = _clean_env(wheel_home, {"NO_COLOR": "1", "TB_SKIP_PLUGIN_CLI": "1"})

            for cmd_args in (
                ["--help"],
                ["skill", "delivery"],
                ["setup", "--defaults", "--no-upstream", "--harnesses", "claude"],
                ["doctor"],
                ["learn", "list"],
            ):
                res = subprocess.run(
                    [str(tb_bin), *cmd_args],
                    capture_output=True,
                    text=True,
                    env=wheel_env,
                    cwd=wheel_home,
                )
                self.assertEqual(
                    res.returncode,
                    0,
                    f"wheel tb {' '.join(cmd_args)} failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}",
                )
                if cmd_args == ["skill", "delivery"]:
                    self.assertIn("delivery", res.stdout.lower())
                elif cmd_args == ["doctor"]:
                    doc = json.loads(res.stdout)
                    self.assertTrue(doc["ok"], f"doctor not ok: {doc}")
                elif cmd_args == ["learn", "list"]:
                    self.assertEqual(json.loads(res.stdout), [])


if __name__ == "__main__":
    unittest.main()
