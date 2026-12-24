import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("flock") and shutil.which("bash"), "autosync runs on Linux")
class Autosync(unittest.TestCase):
    def test_recovers_after_a_blocked_run(self):
        """A failed check leaves files staged; the next run must still reach origin/main."""
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            env = {k: v for k, v in os.environ.items() if not k.startswith(("TINDERBOX_", "GIT_"))}
            env.update(HOME=tmp, XDG_RUNTIME_DIR=tmp, GIT_CONFIG_NOSYSTEM="1")

            def git(repo, *args):
                return subprocess.run(
                    ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                    env=env, check=True, capture_output=True, text=True,
                ).stdout

            origin, clone = home / "origin", home / "clone"
            (origin / "scripts").mkdir(parents=True)
            (origin / "scripts/sync-from-vm.sh").write_text("#!/bin/sh\nexit 0\n")
            (origin / "scripts/sync-from-vm.sh").chmod(0o755)
            (origin / "README.md").write_text("one\n")
            git(origin, "init", "-q", "-b", "main")
            git(origin, "add", "-A")
            git(origin, "commit", "-qm", "one")
            subprocess.run(["git", "clone", "-q", str(origin), str(clone)], env=env, check=True)

            # What a blocked run leaves behind, while origin/main moves on.
            (clone / "README.md").write_text("blocked\n")
            (clone / "new.md").write_text("blocked\n")
            git(clone, "add", "-A")
            (clone / "README.md").write_text("blocked again\n")
            (origin / "README.md").write_text("two\n")
            (origin / "new.md").write_text("two\n")
            git(origin, "add", "-A")
            git(origin, "commit", "-qm", "two")

            env.update(TINDERBOX_REMOTE=str(origin), TINDERBOX_AUTOSYNC_DIR=str(clone))
            run = subprocess.run(
                ["bash", str(ROOT / "scripts/autosync.sh"), "--dry-run"],
                env=env, capture_output=True, text=True,
            )
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertIn("no changes", run.stdout)
            self.assertEqual(git(clone, "rev-parse", "HEAD"), git(origin, "rev-parse", "HEAD"))
            self.assertEqual(git(clone, "status", "--porcelain"), "")


if __name__ == "__main__":
    unittest.main()
