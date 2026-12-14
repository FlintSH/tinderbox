import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE = Path.home() / ".local/state/tinderbox"
CONFIG = Path.home() / ".config/tinderbox"


def git(*args):
    p = subprocess.run(["git", *args], text=True, capture_output=True)
    return p.stdout.strip() if p.returncode == 0 else ""


def project():
    return Path(git("rev-parse", "--show-toplevel") or os.getcwd())


def identity():
    base = git("rev-parse", "--path-format=absolute", "--git-common-dir")
    return hashlib.sha256((base or str(project())).encode()).hexdigest()[:20]


def save(path, data):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as out:
        json.dump(data, out, indent=2)
        out.write("\n")
    os.replace(out.name, path)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()
