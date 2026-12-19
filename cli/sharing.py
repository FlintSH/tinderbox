"""One-time multipart transfers via the user's authenticated stdio bridge."""

import json
import mimetypes
import os
import re
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from common import STATE, digest, file_lock, is_windows, save


def bridge():
    return Path(
        os.environ.get("TB_FLARE_BRIDGE", Path.home() / ".config/flare-agent/flare-mcp")
    )


def _readline_timeout(stream, timeout=95):
    if not is_windows():
        import select

        if not select.select([stream], [], [], timeout)[0]:
            raise ValueError("MCP timeout")
        return stream.readline()
    import queue
    import threading

    q = queue.Queue(maxsize=1)

    def _read():
        try:
            q.put((True, stream.readline()))
        except Exception as exc:
            q.put((False, exc))

    t = threading.Thread(target=_read, daemon=True)
    t.start()
    try:
        ok, val = q.get(timeout=timeout)
    except queue.Empty:
        raise ValueError("MCP timeout") from None
    if not ok:
        raise val
    return val


class Client:
    def __init__(self):
        self.p = subprocess.Popen(
            [bridge()],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        self.seq = 0

    def send(self, method, params, notify=False):
        self.seq += 1
        msg = dict(jsonrpc="2.0", method=method, params=params)
        if not notify:
            msg["id"] = self.seq
        print(json.dumps(msg), file=self.p.stdin, flush=True)
        if notify:
            return
        answer = json.loads(_readline_timeout(self.p.stdout, 95))
        if answer.get("id") != self.seq or "error" in answer:
            raise ValueError("MCP failed. Check sign-in and Agent access.")
        return answer["result"]

    def call(self, name, **args):
        r = self.send("tools/call", dict(name=name, arguments=args))
        if r.get("isError"):
            raise ValueError(
                f"{name} rejected. Check permissions, profile and file limits."
            )
        return r.get("structuredContent") or json.loads(r["content"][0]["text"])

    def __enter__(self):
        try:
            self.send(
                "initialize",
                dict(
                    protocolVersion="2025-06-18",
                    capabilities={},
                    clientInfo=dict(name="tinderbox", version="3"),
                ),
            )
            self.send("notifications/initialized", {}, True)
            return self
        except Exception:
            self.close()
            raise

    def close(self):
        self.p.stdin.close()
        try:
            self.p.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.p.kill()
            self.p.wait()
        self.p.stdout.close()

    def __exit__(self, *args):
        self.close()


def origin(url):
    u = urlsplit(url)
    if (
        u.scheme != "https"
        or not u.hostname
        or u.username
        or re.search(r'[\s"\\]', url)
    ):
        raise ValueError("Expected HTTPS")
    return u.netloc


def curl(url, args):
    origin(url)
    # Pass the capability over a pipe, never in argv or logs.
    with tempfile.TemporaryFile(mode="w+") as cfg:
        cfg.write('url = "' + url + '"\n')
        cfg.seek(0)
        p = subprocess.run(
            [
                "curl",
                "-q",
                "-fs",
                "--proto",
                "=https",
                "--max-time",
                "900",
                "-K",
                "-",
                *args,
            ],
            stdin=cfg,
            capture_output=True,
        )
    if p.returncode:
        raise ValueError("Transfer failed. Check recent uploads before retrying.")
    return p.stdout


def transfer(path, ticket, mime):
    if path.stat().st_size > ticket.get("max_file_bytes", float("inf")):
        raise ValueError("File exceeds upload limit")
    # Quote curl's multipart grammar so commas and semicolons are ordinary filename bytes.
    local = (
        str(path.resolve()).replace(chr(92), chr(92) * 2).replace('"', chr(92) + '"')
    )
    data = json.loads(
        curl(ticket["upload_url"], ["-F", f'file=@"{local}";type={mime}'])
    )["data"]
    if origin(data["pageUrl"]) != origin(ticket["upload_url"]):
        raise ValueError("Unexpected share host")
    return data["id"]


def verify(client, fid, size, visibility):
    item = client.call("get_file", file=fid)["file"]
    url = item["url"]
    origin(url)
    if (
        urlsplit(url).query
        or item["size_bytes"] != size
        or (visibility and item["visibility"] != visibility)
    ):
        raise ValueError("Share size, URL or visibility mismatch")
    if (
        item["visibility"] == "public"
        and curl(url, ["-o", os.devnull, "-w", "%{http_code}"]) != b"200"
    ):
        raise ValueError("Share page unavailable")
    return dict(url=url, size=size, verified=True, visibility=item["visibility"])


def share(path, visibility=None, fresh=False):
    if (
        path.is_symlink()
        or not path.is_file()
        or path.name.startswith(".env")
        or path.suffix.lower() in (".key", ".pem", ".p12")
        or path.name in ("id_rsa", "id_ed25519", "token")
    ):
        raise ValueError("Select an ordinary deliverable")
    if any(ord(c) < 32 for c in str(path)):
        raise ValueError("Invalid filename")
    size = path.stat().st_size
    key = digest(path)
    import hashlib

    label = hashlib.sha256(path.name.encode()).hexdigest()[:16]
    cache = (
        STATE
        / "shares"
        / (key + "-" + label + "-" + (visibility or "default") + ".json")
    )
    if is_windows():
        cache.parent.mkdir(parents=True, exist_ok=True)
    else:
        cache.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with cache.with_suffix(".lock").open("a+") as lock, Client() as client:
        with file_lock(lock.fileno()):
            if cache.exists() and not fresh:
                row = json.loads(cache.read_text())
                if row["name"] == path.name:
                    if not row.get("id"):
                        raise ValueError(
                            "Unconfirmed transfer. Check recent uploads before using --new."
                        )
                    return verify(client, row["id"], size, visibility)
            mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
            options = dict(filename=path.name, mime_type=mime)
            if visibility:
                options["visibility"] = visibility
            ticket = client.call("create_upload_url", **options)
            if size > ticket.get("max_file_bytes", float("inf")):
                raise ValueError("File exceeds upload limit")
            save(cache, dict(name=path.name))
            fid = transfer(path, ticket, mime)
            save(cache, dict(name=path.name, id=fid))
            if digest(path) != key:
                cache.unlink()
                raise ValueError("File changed during upload")
            return verify(client, fid, size, visibility)
