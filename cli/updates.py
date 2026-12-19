"""Release checking, auto-update engine, and `tb update` command.

Pure Python 3.10+ stdlib, zero external dependencies, cross-platform across
Linux, macOS, and Windows.
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

import common
import config
import theme

DEFAULT_REPO = "FlintSH/tinderbox"
DEFAULT_INTERVAL = 24 * 3600
AUTO_COOLDOWN = 6 * 3600

_DEFAULT_STATE = common.STATE
_DEFAULT_CONFIG = common.CONFIG

CACHE_FILE = common.STATE / "update-check.json"
INSTALLED_FILE = common.STATE / "installed-release.json"
LOCK_FILE = common.STATE / "update.lock"

_SEMVER_RE = re.compile(r"^v?([0-9]+)\.([0-9]+)\.([0-9]+)$")
_URL_USERINFO_RE = re.compile(r"^([a-zA-Z][a-zA-Z0-9+.-]*://)([^/@\s]+)@")
_SCP_USERPASS_RE = re.compile(r"^([^:@/\s]+):([^@/\s]+)@([^:/\s]+:.+)$")
_SCP_ORIGIN_RE = re.compile(r"^(?:[^:@/\s]+(?::[^@/\s]+)?@)?([^:/\s]+):(.+)$")
_SUPPRESSED_CMDS = frozenset({"update", "setup", "skill", "decision", "telemetry"})
_LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
_MAX_RESPONSE_BYTES = 1024 * 1024
_BG_PROCS: list[subprocess.Popen[Any]] = []


def _state_dir(
    state_dir: Path | str | None = None,
    home: Path | str | None = None,
) -> Path:
    if state_dir is not None:
        return Path(state_dir)
    if home is not None:
        return Path(home) / ".local/state/tinderbox"
    if common.STATE != _DEFAULT_STATE:
        return Path(common.STATE)
    return Path.home() / ".local/state/tinderbox"


def _config_file(home: Path | str | None = None) -> Path:
    if home is not None:
        return Path(home) / ".config/tinderbox/config.json"
    if common.CONFIG != _DEFAULT_CONFIG:
        return Path(common.CONFIG) / "config.json"
    return Path.home() / ".config/tinderbox/config.json"


def _cache_path(
    state_dir: Path | str | None = None,
    home: Path | str | None = None,
) -> Path:
    return _state_dir(state_dir, home) / "update-check.json"


def _installed_path(
    state_dir: Path | str | None = None,
    home: Path | str | None = None,
) -> Path:
    return _state_dir(state_dir, home) / "installed-release.json"


def _lock_path(
    state_dir: Path | str | None = None,
    home: Path | str | None = None,
) -> Path:
    return _state_dir(state_dir, home) / "update.lock"


def _check_interval() -> int:
    raw = os.environ.get("TB_UPDATE_CHECK_INTERVAL", "").strip()
    if raw:
        try:
            val = int(raw)
            if val >= 0:
                return val
        except ValueError:
            pass
    return DEFAULT_INTERVAL


def _clean_git_env() -> dict[str, str]:
    env = dict(os.environ)
    for key in (
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_INDEX_FILE",
        "GIT_OBJECT_DIRECTORY",
        "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    ):
        env.pop(key, None)
    return env


def _git_run(root: Path, *args: str, timeout: int = 30) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(root), *args],
        text=True,
        capture_output=True,
        env=_clean_git_env(),
        timeout=timeout,
    )


def parse_semver(tag: str | None) -> tuple[int, int, int] | None:
    """Parse vX.Y.Z or X.Y.Z SemVer tags while ignoring CalVer tags (major >= 2000)."""
    if not isinstance(tag, str):
        return None
    match = _SEMVER_RE.match(tag.strip())
    if not match:
        return None
    major, minor, patch = int(match.group(1)), int(match.group(2)), int(match.group(3))
    if major >= 2000:
        return None
    return (major, minor, patch)


def format_version(ver: str | tuple[int, int, int]) -> str:
    """Format a version string or tuple as vX.Y.Z."""
    if isinstance(ver, tuple) and len(ver) == 3:
        major, minor, patch = ver
        if (
            isinstance(major, int)
            and isinstance(minor, int)
            and isinstance(patch, int)
            and not isinstance(major, bool)
            and not isinstance(minor, bool)
            and not isinstance(patch, bool)
        ):
            return f"v{major}.{minor}.{patch}"
        raise ValueError(f"Invalid version tuple: {ver!r}")
    if isinstance(ver, str):
        parsed = parse_semver(ver)
        if parsed is not None:
            return f"v{parsed[0]}.{parsed[1]}.{parsed[2]}"
        cleaned = ver.strip()
        if cleaned:
            return cleaned if cleaned.startswith("v") else f"v{cleaned}"
    raise ValueError(f"Invalid version: {ver!r}")


def is_newer(latest: str | None, current: str | None) -> bool:
    """Return True when both versions are valid SemVer and latest > current."""
    a = parse_semver(latest)
    b = parse_semver(current)
    if a is None or b is None:
        return False
    return a > b


def _version_tuple_str(ver: tuple[int, int, int]) -> str:
    return f"{ver[0]}.{ver[1]}.{ver[2]}"


def _read_version_file(root: Path) -> tuple[int, int, int] | None:
    version_file = root / "VERSION"
    if not version_file.is_file():
        return None
    try:
        return parse_semver(version_file.read_text(encoding="utf-8").strip())
    except OSError:
        return None


def _read_json_dict(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def current_version(
    root: Path | None = None,
    state_dir: Path | str | None = None,
) -> str:
    """Resolve the currently installed SemVer version (X.Y.Z)."""
    base = Path(root) if root is not None else common.ROOT
    if (base / ".git").exists():
        try:
            exact = _git_run(base, "tag", "--points-at", "HEAD")
            if exact.returncode == 0:
                exact_versions = [
                    parsed
                    for line in exact.stdout.splitlines()
                    if (parsed := parse_semver(line)) is not None
                ]
                if exact_versions:
                    return _version_tuple_str(max(exact_versions))
        except (OSError, subprocess.SubprocessError):
            pass

        candidates: list[tuple[int, int, int]] = []
        try:
            merged = _git_run(base, "tag", "--merged", "HEAD")
            if merged.returncode == 0:
                merged_versions = [
                    parsed
                    for line in merged.stdout.splitlines()
                    if (parsed := parse_semver(line)) is not None
                ]
                if merged_versions:
                    candidates.append(max(merged_versions))
        except (OSError, subprocess.SubprocessError):
            pass

        file_ver = _read_version_file(base)
        if file_ver is not None:
            candidates.append(file_ver)

        if candidates:
            return _version_tuple_str(max(candidates))
        return common.VERSION

    candidates = []
    installed = _read_json_dict(_installed_path(state_dir))
    inst_ver = parse_semver(installed.get("version"))
    if inst_ver is not None:
        candidates.append(inst_ver)

    file_ver = _read_version_file(base)
    if file_ver is not None:
        candidates.append(file_ver)

    if candidates:
        return _version_tuple_str(max(candidates))
    return common.VERSION


def _redact_origin(origin: str | None) -> str | None:
    if not origin:
        return None
    cleaned = origin.strip()
    if not cleaned:
        return None
    redacted = _URL_USERINFO_RE.sub(r"\1***@", cleaned)
    if redacted == cleaned:
        redacted = _SCP_USERPASS_RE.sub(r"***@\3", cleaned)
    return redacted


def _expected_repo(repo: str | None = None) -> str:
    raw = repo if repo is not None else os.environ.get("TINDERBOX_REPO", "")
    raw = raw.strip() if isinstance(raw, str) else ""
    return raw or DEFAULT_REPO


def _normalize_repo_slug(value: str) -> str:
    text = value.strip().rstrip("/")
    if text.endswith(".git"):
        text = text[:-4]
    return text.strip("/").lower()


def _origin_matches_repo(origin: str | None, expected: str) -> bool:
    if not origin or not expected:
        return False
    raw_origin = origin.strip()
    raw_expected = expected.strip()

    norm_expected = _normalize_repo_slug(raw_expected)
    if not norm_expected:
        return False

    if raw_origin.lower().startswith("file://") or raw_expected.lower().startswith("file://"):
        origin_path = (
            urllib.parse.unquote(urllib.parse.urlparse(raw_origin).path)
            if raw_origin.lower().startswith("file://")
            else raw_origin
        )
        expected_path = (
            urllib.parse.unquote(urllib.parse.urlparse(raw_expected).path)
            if raw_expected.lower().startswith("file://")
            else raw_expected
        )
        norm_origin_path = _normalize_repo_slug(origin_path.replace("\\", "/"))
        norm_exp_path = _normalize_repo_slug(expected_path.replace("\\", "/"))
        if norm_origin_path == norm_exp_path:
            return True
        return norm_origin_path.endswith("/" + norm_exp_path)

    parsed = urllib.parse.urlparse(raw_origin)
    if parsed.scheme in ("http", "https", "ssh", "git") and parsed.netloc:
        origin_slug = _normalize_repo_slug(parsed.path)
        return origin_slug == norm_expected

    scp = _SCP_ORIGIN_RE.match(raw_origin)
    if scp:
        origin_slug = _normalize_repo_slug(scp.group(2))
        return origin_slug == norm_expected

    norm_origin = _normalize_repo_slug(raw_origin.replace("\\", "/"))
    return norm_origin == norm_expected or norm_origin.endswith("/" + norm_expected)


def detect_install(root: Path | None = None) -> dict[str, Any]:
    """Detect how tinderbox was installed and whether background auto-update is safe."""
    base = Path(root) if root is not None else common.ROOT
    if (base / ".git").exists():
        try:
            status_proc = _git_run(base, "status", "--porcelain")
            branch_proc = _git_run(base, "branch", "--show-current")
            origin_proc = _git_run(base, "remote", "get-url", "origin")
        except (OSError, subprocess.SubprocessError):
            return {
                "kind": "dev",
                "root": str(base),
                "branch": None,
                "dirty": False,
                "origin": None,
                "auto_safe": False,
                "reason": "git unavailable",
            }

        if status_proc.returncode != 0 or branch_proc.returncode != 0:
            return {
                "kind": "dev",
                "root": str(base),
                "branch": None,
                "dirty": False,
                "origin": None,
                "auto_safe": False,
                "reason": "unreadable git checkout",
            }

        dirty = bool(status_proc.stdout.strip())
        branch = branch_proc.stdout.strip()
        raw_origin = origin_proc.stdout.strip() if origin_proc.returncode == 0 else None
        origin = _redact_origin(raw_origin)

        if dirty:
            return {
                "kind": "dev",
                "root": str(base),
                "branch": branch,
                "dirty": True,
                "origin": origin,
                "auto_safe": False,
                "reason": "dirty working tree",
            }

        if branch not in ("", "main"):
            return {
                "kind": "dev",
                "root": str(base),
                "branch": branch,
                "dirty": False,
                "origin": origin,
                "auto_safe": False,
                "reason": f"on branch {branch}",
            }

        expected = _expected_repo()
        origin_ok = _origin_matches_repo(raw_origin, expected)
        if not raw_origin:
            reason = "no origin remote"
        elif not origin_ok:
            reason = "origin does not match expected repo"
        else:
            reason = "clean release checkout" if branch == "" else "clean main checkout"

        return {
            "kind": "git",
            "root": str(base),
            "branch": branch,
            "dirty": False,
            "origin": origin,
            "auto_safe": bool(origin_ok),
            "reason": reason,
        }

    env_paths = f"{sys.prefix}\n{sys.executable}".lower()
    if "uv/tools" in env_paths or "uv\\tools" in env_paths:
        kind = "uv"
    elif "pipx" in env_paths:
        kind = "pipx"
    else:
        kind = "pip"

    return {
        "kind": kind,
        "root": str(base),
        "branch": None,
        "dirty": False,
        "origin": None,
        "auto_safe": False,
        "reason": f"{kind} install",
    }


def _validate_update_url(url: str, *, allow_local_http: bool) -> str:
    parsed = urllib.parse.urlparse(url)
    scheme = parsed.scheme.lower()
    host = (parsed.hostname or "").lower()
    if scheme == "https" and host:
        return url
    if allow_local_http and scheme == "http" and host in _LOCAL_HOSTS:
        return url
    raise ValueError(f"Refusing non-HTTPS update URL: {url}")


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    def __init__(self, allow_local_http: bool) -> None:
        super().__init__()
        self._allow_local_http = allow_local_http

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        resolved = urllib.parse.urljoin(req.full_url, newurl)
        _validate_update_url(resolved, allow_local_http=self._allow_local_http)
        return super().redirect_request(req, fp, code, msg, headers, resolved)


def _save_cache(
    payload: dict[str, Any],
    state_dir: Path | str | None = None,
    home: Path | str | None = None,
) -> dict[str, Any]:
    cache_file = _cache_path(state_dir, home)
    common.save(cache_file, payload)
    return payload


def fetch_latest(
    repo: str | None = None,
    timeout: int | float = 3,
    state_dir: Path | str | None = None,
) -> dict[str, Any]:
    """Fetch the latest GitHub release and atomically update update-check.json."""
    custom_url = os.environ.get("TB_UPDATE_URL", "").strip()
    allow_local_http = bool(custom_url)
    if custom_url:
        endpoint = custom_url
    else:
        slug = _expected_repo(repo)
        endpoint = f"https://api.github.com/repos/{slug}/releases/latest"

    _validate_update_url(endpoint, allow_local_http=allow_local_http)

    cache_file = _cache_path(state_dir)
    prev = _read_json_dict(cache_file)
    prev_auto = prev.get("last_auto_attempt")
    now = int(time.time())

    req = urllib.request.Request(
        endpoint,
        headers={
            "User-Agent": "tinderbox-cli",
            "Accept": "application/vnd.github+json",
        },
    )
    opener = urllib.request.build_opener(_SafeRedirectHandler(allow_local_http))

    try:
        with opener.open(req, timeout=timeout) as resp:
            final_url = resp.geturl()
            if final_url:
                _validate_update_url(final_url, allow_local_http=allow_local_http)
            raw_bytes = resp.read(_MAX_RESPONSE_BYTES)
        data = json.loads(raw_bytes.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Release payload must be a JSON object")
    except (
        urllib.error.URLError,
        urllib.error.HTTPError,
        TimeoutError,
        OSError,
        ValueError,
    ):
        payload: dict[str, Any] = {
            "checked_at": now,
            "latest": prev.get("latest"),
            "tag": prev.get("tag"),
            "url": prev.get("url"),
            "error": "unreachable",
        }
        if isinstance(prev_auto, (int, float)):
            payload["last_auto_attempt"] = int(prev_auto)
        return _save_cache(payload, state_dir=state_dir)

    ver_str: str | None = None
    tag: str | None = None
    html_url: str | None = None

    if not data.get("draft") and not data.get("prerelease"):
        raw_tag = data.get("tag_name")
        parsed = parse_semver(raw_tag if isinstance(raw_tag, str) else None)
        if parsed is not None:
            ver_str = _version_tuple_str(parsed)
            tag = raw_tag.strip() if isinstance(raw_tag, str) else format_version(parsed)
            raw_html = data.get("html_url")
            if isinstance(raw_html, str) and raw_html.startswith("https://"):
                html_url = raw_html

    payload = {
        "checked_at": now,
        "latest": ver_str,
        "tag": tag,
        "url": html_url,
        "error": None,
    }
    if isinstance(prev_auto, (int, float)):
        payload["last_auto_attempt"] = int(prev_auto)
    return _save_cache(payload, state_dir=state_dir)


def _checks_suppressed() -> bool:
    if os.environ.get("TB_NO_UPDATE_CHECK") == "1":
        return True
    if os.environ.get("CI"):
        return True
    if theme.in_agent_env():
        return True
    return False


def spawn_background_check(
    state_dir: Path | str | None = None,
    home: Path | str | None = None,
) -> bool:
    """Spawn a detached background process to refresh update-check.json."""
    if _checks_suppressed():
        return False

    target_state = _state_dir(state_dir, home)
    cli_dir = str(Path(__file__).resolve().parent)
    code = (
        "import sys; sys.path.insert(0, sys.argv[1]); "
        "import updates; "
        "updates.fetch_latest(state_dir=sys.argv[2] or None)"
    )
    cmd = [sys.executable, "-B", "-c", code, cli_dir, str(target_state)]

    kwargs: dict[str, Any] = {
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "close_fds": True,
    }
    if common.is_windows():
        detached = getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
        no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        kwargs["creationflags"] = detached | no_window
    else:
        kwargs["start_new_session"] = True

    try:
        _BG_PROCS[:] = [p for p in _BG_PROCS if p.poll() is None]
        proc = subprocess.Popen(cmd, **kwargs)
        _BG_PROCS.append(proc)
        return True
    except OSError:
        return False


def _record_auto_attempt(
    state_dir: Path | str | None = None,
    home: Path | str | None = None,
) -> None:
    cache_file = _cache_path(state_dir, home)
    data = _read_json_dict(cache_file)
    data["last_auto_attempt"] = int(time.time())
    _save_cache(data, state_dir=state_dir, home=home)


def _sync_configured_setup(
    *,
    base_root: Path,
    base_home: Path,
    cfg_file: Path,
    skip_upstream: bool,
) -> bool:
    cfg = config.load(cfg_file)
    if not cfg.get("configured"):
        return False

    import setup
    import startup

    restore_cfg = False
    apply_cfg = cfg
    if skip_upstream and cfg.get("packs", {}).get("upstream_skills", True):
        apply_cfg = copy.deepcopy(cfg)
        apply_cfg["packs"]["upstream_skills"] = False
        restore_cfg = True

    old_common_root = common.ROOT
    old_startup_root = startup.ROOT
    try:
        if base_root != old_common_root:
            common.ROOT = base_root
            startup.ROOT = base_root
        setup.apply_setup(apply_cfg, dry_run=False, home=base_home)
        if restore_cfg:
            config.save_config(cfg, path=cfg_file)
    finally:
        common.ROOT = old_common_root
        startup.ROOT = old_startup_root
    return True


def _save_installed_release(
    *,
    version: str,
    tag: str,
    method: str,
    state_dir: Path,
) -> None:
    common.save(
        _installed_path(state_dir),
        {
            "version": version,
            "tag": tag,
            "method": method,
            "installed_at": int(time.time()),
        },
    )


def apply_update(
    check_only: bool = False,
    force: bool = False,
    dry_run: bool = False,
    auto: bool = False,
    home: Path | str | None = None,
    root: Path | str | None = None,
    state_dir: Path | str | None = None,
) -> dict[str, Any]:
    """Check for and apply a tinderbox release update."""
    base_root = Path(root) if root is not None else common.ROOT
    base_home = Path(home) if home is not None else Path.home()
    target_state = _state_dir(state_dir, home)
    cfg_file = _config_file(home)

    now = int(time.time())
    info: dict[str, Any]
    if auto:
        cached = _read_json_dict(_cache_path(target_state))
        checked_at = cached.get("checked_at")
        fresh = (
            isinstance(checked_at, (int, float))
            and (now - checked_at) < _check_interval()
            and parse_semver(cached.get("latest")) is not None
        )
        info = cached if fresh else fetch_latest(state_dir=target_state)
    else:
        info = fetch_latest(state_dir=target_state)

    latest = info.get("latest") if isinstance(info.get("latest"), str) else None
    tag = info.get("tag") if isinstance(info.get("tag"), str) else None
    url = info.get("url") if isinstance(info.get("url"), str) else None
    check_error = info.get("error") if isinstance(info.get("error"), str) else None

    current = current_version(root=base_root, state_dir=target_state)
    install_info = detect_install(root=base_root)

    if not latest or parse_semver(latest) is None:
        if check_only:
            return {
                "ok": check_error is None,
                "action": "check",
                "current": current,
                "latest": None,
                "update_available": False,
                "install": install_info,
                "url": url,
                "error": check_error or "no release found",
            }
        return {
            "ok": False,
            "action": "error",
            "current": current,
            "latest": None,
            "updated": False,
            "install": install_info,
            "url": url,
            "error": check_error or "could not determine latest release",
        }

    if check_only:
        return {
            "ok": True,
            "action": "check",
            "current": current,
            "latest": latest,
            "update_available": is_newer(latest, current),
            "install": install_info,
            "url": url,
        }

    if not force and not is_newer(latest, current):
        return {
            "ok": True,
            "action": "noop",
            "current": current,
            "latest": latest,
            "updated": False,
            "message": f"already up to date (v{current})",
            "install": install_info,
            "url": url,
        }

    kind = install_info["kind"]
    if kind == "dev":
        return {
            "ok": True,
            "action": "skipped",
            "current": current,
            "latest": latest,
            "updated": False,
            "reason": f"local checkout ({install_info['reason']}); pull manually",
            "install": install_info,
            "url": url,
        }

    if auto and not install_info["auto_safe"]:
        return {
            "ok": True,
            "action": "skipped",
            "current": current,
            "latest": latest,
            "updated": False,
            "reason": install_info["reason"],
            "install": install_info,
            "url": url,
        }

    target_tag = tag if tag and parse_semver(tag) is not None else format_version(latest)

    if common.is_windows():
        target_state.mkdir(parents=True, exist_ok=True)
    else:
        target_state.mkdir(mode=0o700, parents=True, exist_ok=True)

    lock_file = _lock_path(target_state)
    with lock_file.open("a+", encoding="utf-8") as lock_fh:
        with common.file_lock(lock_fh):
            if auto:
                _record_auto_attempt(state_dir=target_state)

            if kind == "git":
                if dry_run:
                    return {
                        "ok": True,
                        "action": "dry-run",
                        "dry_run": True,
                        "current": current,
                        "latest": latest,
                        "tag": target_tag,
                        "updated": False,
                        "install": install_info,
                        "url": url,
                        "commands": [
                            f"git -C {base_root} fetch --tags --quiet origin",
                            f"git -C {base_root} -c advice.detachedHead=false checkout --quiet {target_tag}",
                        ],
                    }

                remote_check = _git_run(
                    base_root, "ls-remote", "--tags", "origin", f"refs/tags/{target_tag}"
                )
                if remote_check.returncode != 0 or not remote_check.stdout.strip():
                    detail = remote_check.stderr.strip() or f"tag {target_tag} not found on origin"
                    return {
                        "ok": False,
                        "action": "error",
                        "current": current,
                        "latest": latest,
                        "updated": False,
                        "install": install_info,
                        "url": url,
                        "error": detail,
                    }

                fetched = _git_run(base_root, "fetch", "--tags", "--quiet", "origin")
                if fetched.returncode != 0:
                    return {
                        "ok": False,
                        "action": "error",
                        "current": current,
                        "latest": latest,
                        "updated": False,
                        "install": install_info,
                        "url": url,
                        "error": fetched.stderr.strip() or "git fetch failed",
                    }

                checked_out = _git_run(
                    base_root,
                    "-c",
                    "advice.detachedHead=false",
                    "checkout",
                    "--quiet",
                    target_tag,
                )
                if checked_out.returncode != 0:
                    return {
                        "ok": False,
                        "action": "error",
                        "current": current,
                        "latest": latest,
                        "updated": False,
                        "install": install_info,
                        "url": url,
                        "error": checked_out.stderr.strip() or f"git checkout {target_tag} failed",
                    }

                _save_installed_release(
                    version=latest,
                    tag=target_tag,
                    method="git",
                    state_dir=target_state,
                )
                synced_setup = _sync_configured_setup(
                    base_root=base_root,
                    base_home=base_home,
                    cfg_file=cfg_file,
                    skip_upstream=auto,
                )
                return {
                    "ok": True,
                    "action": "updated",
                    "current": current,
                    "latest": latest,
                    "tag": target_tag,
                    "updated": True,
                    "synced_setup": synced_setup,
                    "install": install_info,
                    "url": url,
                }

            if kind in ("uv", "pipx"):
                if auto:
                    return {
                        "ok": True,
                        "action": "skipped",
                        "current": current,
                        "latest": latest,
                        "updated": False,
                        "reason": f"{kind} install; run tb update manually",
                        "install": install_info,
                        "url": url,
                    }

                repo_slug = _expected_repo()
                spec = f"git+https://github.com/{repo_slug}.git@{target_tag}"
                if kind == "uv":
                    cmd = ["uv", "tool", "install", "--force", spec]
                else:
                    cmd = ["pipx", "install", "--force", spec]

                if dry_run:
                    return {
                        "ok": True,
                        "action": "dry-run",
                        "dry_run": True,
                        "current": current,
                        "latest": latest,
                        "tag": target_tag,
                        "updated": False,
                        "install": install_info,
                        "url": url,
                        "commands": [" ".join(cmd)],
                    }

                try:
                    proc = subprocess.run(cmd, text=True, capture_output=True)
                except OSError as exc:
                    return {
                        "ok": False,
                        "action": "error",
                        "current": current,
                        "latest": latest,
                        "updated": False,
                        "install": install_info,
                        "url": url,
                        "error": str(exc),
                    }
                if proc.returncode != 0:
                    detail = (proc.stderr or proc.stdout).strip() or f"{kind} install failed"
                    return {
                        "ok": False,
                        "action": "error",
                        "current": current,
                        "latest": latest,
                        "updated": False,
                        "install": install_info,
                        "url": url,
                        "error": detail,
                    }

                _save_installed_release(
                    version=latest,
                    tag=target_tag,
                    method=kind,
                    state_dir=target_state,
                )
                synced_setup = _sync_configured_setup(
                    base_root=base_root,
                    base_home=base_home,
                    cfg_file=cfg_file,
                    skip_upstream=False,
                )
                return {
                    "ok": True,
                    "action": "updated",
                    "current": current,
                    "latest": latest,
                    "tag": target_tag,
                    "updated": True,
                    "synced_setup": synced_setup,
                    "install": install_info,
                    "url": url,
                }

            repo_slug = _expected_repo()
            hint_cmd = f"pip install --upgrade git+https://github.com/{repo_slug}.git@{target_tag}"
            return {
                "ok": True,
                "action": "manual",
                "current": current,
                "latest": latest,
                "tag": target_tag,
                "updated": False,
                "reason": "pip install; upgrade manually",
                "command": hint_cmd,
                "install": install_info,
                "url": url,
            }


def post_command_hook(
    cmd: str | None,
    pretty: bool,
    home: Path | str | None = None,
    root: Path | str | None = None,
    state_dir: Path | str | None = None,
) -> str | None:
    """Fast post-command update check, hint, or silent auto-update for interactive CLI runs."""
    if not pretty:
        return None
    if _checks_suppressed():
        return None
    if cmd in _SUPPRESSED_CMDS:
        return None

    cfg = config.load(_config_file(home))
    mode = config.update_mode(cfg)
    if mode == "off":
        return None

    target_state = _state_dir(state_dir, home)
    cache = _read_json_dict(_cache_path(target_state))
    now = int(time.time())
    checked_at = cache.get("checked_at")
    if not isinstance(checked_at, (int, float)) or (now - checked_at) >= _check_interval():
        spawn_background_check(state_dir=target_state)

    latest = cache.get("latest") if isinstance(cache.get("latest"), str) else None
    current = current_version(root=root, state_dir=target_state)
    if not is_newer(latest, current):
        return None

    if mode == "notify":
        return theme.hint(f"update available: v{current} -> v{latest} (run tb update)")

    if mode == "auto":
        last_auto = cache.get("last_auto_attempt")
        past_cooldown = (
            not isinstance(last_auto, (int, float))
            or (now - last_auto) >= AUTO_COOLDOWN
        )
        install_info = detect_install(root=root)
        if install_info["auto_safe"] and past_cooldown:
            try:
                res = apply_update(
                    auto=True,
                    home=home,
                    root=root,
                    state_dir=target_state,
                )
            except Exception:
                res = None
            if isinstance(res, dict) and res.get("updated"):
                return theme.status_line(
                    "ok", f"updated tinderbox v{current} -> v{latest}"
                )
        return theme.hint(f"update available: v{current} -> v{latest} (run tb update)")

    return None


def register(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--check",
        action="store_true",
        help="check if a newer release is available without installing",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="reinstall even if already on the latest version",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="preview what would be updated without making changes",
    )
    parser.add_argument(
        "--background-check",
        action="store_true",
        help=argparse.SUPPRESS,
    )


def run(args: argparse.Namespace) -> dict[str, Any]:
    if getattr(args, "background_check", False):
        try:
            fetch_latest()
        except ValueError:
            pass
        return {"ok": True, "checked": True}
    return apply_update(
        check_only=bool(getattr(args, "check", False)),
        force=bool(getattr(args, "force", False)),
        dry_run=bool(getattr(args, "dry_run", False)),
    )
