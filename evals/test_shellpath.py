import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "cli"))

import shellpath  # noqa: E402


def _env(home: Path, shells=(), **extra) -> dict:
    """A PATH holding fake executables for exactly the given shells."""
    fake = home / "fake-bin"
    fake.mkdir(parents=True, exist_ok=True)
    for name in shells:
        exe = fake / name
        exe.write_text("#!/bin/sh\n", encoding="utf-8")
        exe.chmod(0o755)
    env = {"HOME": str(home), "PATH": str(fake)}
    env.update(extra)
    return env


def _shell_finds_tb(argv, home: Path, bin_dir: Path) -> bool:
    env = {"HOME": str(home), "PATH": "/usr/bin:/bin", "TERM": "dumb"}
    res = subprocess.run(
        argv + ["command -v tb"],
        capture_output=True,
        text=True,
        env=env,
        stdin=subprocess.DEVNULL,
        timeout=20,
    )
    return res.stdout.strip() == str(bin_dir / "tb")


class ShellPathTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.bin = self.home / ".local/bin"

    def tearDown(self):
        self.tmp.cleanup()

    def files(self, results):
        return {Path(r["file"]).relative_to(self.home).as_posix(): r["state"] for r in results}

    def test_writes_each_installed_shell_and_is_idempotent(self):
        env = _env(self.home, ("bash", "zsh", "fish"))
        first = self.files(shellpath.ensure(self.bin, self.home, env, platform="linux"))
        self.assertEqual(
            first,
            {
                ".profile": "added",
                ".bashrc": "added",
                ".zshenv": "added",
                ".config/fish/conf.d/tinderbox.fish": "added",
            },
        )
        fish = (self.home / ".config/fish/conf.d/tinderbox.fish").read_text()
        self.assertIn('set -gx PATH "$HOME/.local/bin" $PATH', fish)
        self.assertNotIn("export", fish)
        self.assertIn('export PATH="$HOME/.local/bin:$PATH"', (self.home / ".profile").read_text())

        again = shellpath.ensure(self.bin, self.home, env, platform="linux")
        self.assertEqual({r["state"] for r in again}, {"kept"})
        self.assertEqual((self.home / ".bashrc").read_text().count(shellpath.BEGIN), 1)

    def test_only_present_shells_and_bash_profile_rules(self):
        env = _env(self.home, ())
        self.assertEqual(
            list(self.files(shellpath.ensure(self.bin, self.home, env, platform="linux"))),
            [".profile"],
        )
        (self.home / ".bash_profile").write_text("# mine\n")
        env = _env(self.home, ("bash",))
        got = self.files(shellpath.ensure(self.bin, self.home, env, platform="linux"))
        self.assertIn(".bash_profile", got)
        self.assertTrue((self.home / ".bash_profile").read_text().startswith("# mine\n\n# >>>"))

        other = Path(tempfile.mkdtemp(dir=self.tmp.name))
        mac = shellpath.ensure(other / "b", other, _env(other, ("bash",)), platform="darwin")
        self.assertIn(str(other / ".bash_profile"), [r["file"] for r in mac])

    def test_custom_dir_update_xdg_zdotdir_and_opt_out(self):
        custom = Path("/opt/tb bin")
        env = _env(
            self.home,
            ("zsh", "fish"),
            ZDOTDIR=str(self.home / "zdot"),
            XDG_CONFIG_HOME=str(self.home / "xdg"),
        )
        with mock.patch.dict(os.environ, {"HOME": str(self.home)}):
            shellpath.ensure(self.bin, self.home, env, platform="linux")
            got = self.files(shellpath.ensure(custom, self.home, env, platform="linux"))
        self.assertEqual(got["zdot/.zshenv"], "updated")
        self.assertEqual(got["xdg/fish/conf.d/tinderbox.fish"], "updated")
        text = (self.home / "zdot/.zshenv").read_text()
        self.assertIn('"/opt/tb bin:$PATH"', text)
        self.assertNotIn("$HOME/.local/bin", text)
        self.assertEqual(text.count(shellpath.BEGIN), 1)

        opt = _env(self.home, ("fish",), TINDERBOX_NO_MODIFY_PATH="1")
        self.assertEqual(shellpath.ensure(self.bin, self.home, opt), [])

    def test_sandbox_home_ignores_real_config_dirs(self):
        outside = Path(tempfile.mkdtemp())
        try:
            env = _env(self.home, ("fish",), XDG_CONFIG_HOME=str(outside))
            got = self.files(shellpath.ensure(self.bin, self.home, env, platform="linux"))
            self.assertIn(".config/fish/conf.d/tinderbox.fish", got)
            self.assertEqual(list(outside.iterdir()), [])
        finally:
            shutil.rmtree(outside)

    def test_real_shells_find_tb(self):
        self.bin.mkdir(parents=True)
        tb = self.bin / "tb"
        tb.write_text("#!/bin/sh\n")
        tb.chmod(0o755)
        shellpath.ensure(self.bin, self.home, _env(self.home, ("bash", "zsh", "fish")), platform="linux")
        cases = [["sh", "-lc"], ["bash", "-lc"], ["bash", "-ic"], ["zsh", "-lc"], ["zsh", "-c"], ["fish", "-lc"], ["fish", "-c"]]
        ran = 0
        for argv in cases:
            if not shutil.which(argv[0]):
                continue
            ran += 1
            exe = [shutil.which(argv[0])] + argv[1:]
            self.assertTrue(_shell_finds_tb(exe, self.home, self.bin), argv)
        self.assertGreater(ran, 0)


class InstallerPathTests(unittest.TestCase):
    def test_install_sh_wires_fish_and_honors_opt_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            # Snapshot the working tree so the installer clones these changes.
            snap = tmp / "src"
            files = subprocess.run(
                ["git", "-C", str(ROOT), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                capture_output=True,
                check=True,
            ).stdout.split(b"\0")
            for rel in filter(None, (f.decode() for f in files)):
                src = ROOT / rel
                if src.is_file():
                    (snap / rel).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, snap / rel)
            git = ["git", "-C", str(snap), "-c", "user.name=t", "-c", "user.email=t@t"]
            subprocess.run(git[:3] + ["init", "-q", "-b", "main"], check=True)
            subprocess.run(git + ["add", "-A"], check=True)
            subprocess.run(git + ["commit", "-qm", "snap"], check=True)

            home = tmp / "home"
            env = _env(home, ("fish",), TINDERBOX_REPO=f"file://{snap}", NO_COLOR="1", SHELL="/usr/bin/fish")
            env["PATH"] += os.pathsep + os.environ["PATH"]
            res = subprocess.run(
                ["sh", str(snap / "install.sh"), "--no-setup"], capture_output=True, text=True, env=env
            )
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertIn("fish: added", res.stdout)
            self.assertIn("open a new terminal", res.stdout)
            self.assertTrue((home / ".config/fish/conf.d/tinderbox.fish").is_file())

            home2 = tmp / "home2"
            env2 = dict(env, HOME=str(home2))
            res2 = subprocess.run(
                ["sh", str(snap / "install.sh"), "--no-setup", "--no-modify-path"],
                capture_output=True,
                text=True,
                env=env2,
            )
            self.assertEqual(res2.returncode, 0, res2.stdout + res2.stderr)
            self.assertIn("fish_add_path", res2.stdout)
            self.assertFalse((home2 / ".config/fish").exists())
            self.assertFalse((home2 / ".profile").exists())


if __name__ == "__main__":
    unittest.main()
