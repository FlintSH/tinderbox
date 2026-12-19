import hashlib
import json
import os
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path


def is_windows():
    return os.name == "nt" or sys.platform == "win32"


def platform_name():
    if is_windows():
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    return "linux"


def _resolve_root():
    here = Path(__file__).resolve()
    packaged = here.parent / "_data"
    if (packaged / "skills").is_dir() and (packaged / "router").is_dir():
        return packaged
    repo = here.parents[1]
    if (repo / "skills").is_dir() and (repo / "router").is_dir():
        return repo
    return repo


ROOT = _resolve_root()


def read_version(root=None) -> str:
    base = Path(root) if root is not None else ROOT
    try:
        text = (base / "VERSION").read_text(encoding="utf-8").strip()
        if text:
            return text
    except OSError:
        pass
    return "0.2.0"


VERSION = read_version()
STATE = Path.home() / ".local/state/tinderbox"
CONFIG = Path.home() / ".config/tinderbox"
SHARE = Path.home() / ".local/share/tinderbox"


def safe_umask():
    if not is_windows() and hasattr(os, "umask"):
        os.umask(0o077)


@contextmanager
def file_lock(fd):
    if not isinstance(fd, int):
        fd = fd.fileno()
    if is_windows():
        import msvcrt

        try:
            if os.fstat(fd).st_size == 0:
                os.lseek(fd, 0, os.SEEK_SET)
                os.write(fd, b"\0")
        except OSError:
            pass
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_LOCK, 1)
        try:
            yield
        finally:
            try:
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
            except OSError:
                pass
    else:
        import fcntl

        fcntl.flock(fd, fcntl.LOCK_EX)
        try:
            yield
        finally:
            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            except OSError:
                pass


def git(*args):
    p = subprocess.run(["git", *args], text=True, capture_output=True)
    return p.stdout.strip() if p.returncode == 0 else ""


def project():
    return Path(git("rev-parse", "--show-toplevel") or os.getcwd())


def identity():
    base = git("rev-parse", "--path-format=absolute", "--git-common-dir")
    return hashlib.sha256((base or str(project())).encode()).hexdigest()[:20]


def save(path, data):
    path = Path(path)
    if is_windows():
        path.parent.mkdir(parents=True, exist_ok=True)
    else:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp_name = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as out:
            tmp_name = out.name
            json.dump(data, out, indent=2)
            out.write("\n")
        if not is_windows():
            os.chmod(tmp_name, 0o600)
        os.replace(tmp_name, path)
    except BaseException:
        if tmp_name:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
        raise


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()
