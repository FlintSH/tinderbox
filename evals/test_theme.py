import argparse
import io
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

CLI_DIR = str(Path(__file__).resolve().parents[1] / "cli")
if CLI_DIR not in sys.path:
    sys.path.insert(0, CLI_DIR)

import store  # noqa: E402
import theme  # noqa: E402


class FakeStream(io.StringIO):
    def __init__(self, tty: bool = True, encoding: str = "utf-8"):
        super().__init__()
        self._tty = tty
        self._encoding = encoding

    def isatty(self) -> bool:
        return self._tty

    @property
    def encoding(self) -> str:
        return self._encoding


def clean_env(**extra: str) -> dict[str, str]:
    base = {
        k: v
        for k, v in os.environ.items()
        if k
        not in (
            "NO_COLOR",
            "TB_NO_COLOR",
            "TB_COLOR",
            "FORCE_COLOR",
            "COLORTERM",
            "TERM",
            "TERM_PROGRAM",
            "WT_SESSION",
            "KITTY_WINDOW_ID",
            "TB_FORMAT",
            "TB_ASCII",
            "CI",
            "T3CODE_THREAD_ID",
            "OPENCODE_SESSION_ID",
            "CLAUDECODE",
            "CLAUDE_CODE_ENTRYPOINT",
            "CODEX_THREAD_ID",
            "CODEX_SANDBOX",
            "ANTIGRAVITY_AGENT",
            "ANTIGRAVITY_SESSION",
        )
    }
    base.update(extra)
    return base


class ColorModeTests(unittest.TestCase):
    def test_no_color_disables_even_on_truecolor_tty(self):
        tty = FakeStream(tty=True)
        with mock.patch.dict(os.environ, clean_env(NO_COLOR="1", COLORTERM="truecolor", TERM="xterm-256color"), clear=True):
            self.assertEqual(theme.color_mode(tty), "none")

    def test_tb_no_color_disables(self):
        tty = FakeStream(tty=True)
        with mock.patch.dict(os.environ, clean_env(TB_NO_COLOR="1", COLORTERM="truecolor"), clear=True):
            self.assertEqual(theme.color_mode(tty), "none")

    def test_term_dumb_disables(self):
        tty = FakeStream(tty=True)
        with mock.patch.dict(os.environ, clean_env(TERM="dumb", COLORTERM="truecolor"), clear=True):
            self.assertEqual(theme.color_mode(tty), "none")

    def test_non_tty_returns_none(self):
        pipe = FakeStream(tty=False)
        with mock.patch.dict(os.environ, clean_env(COLORTERM="truecolor", TERM="xterm-256color"), clear=True):
            self.assertEqual(theme.color_mode(pipe), "none")

    def test_truecolor_256_and_16_detection(self):
        tty = FakeStream(tty=True)
        with mock.patch.dict(os.environ, clean_env(COLORTERM="truecolor", TERM="xterm-256color"), clear=True):
            self.assertEqual(theme.color_mode(tty), "truecolor")
        with mock.patch.dict(os.environ, clean_env(TERM="xterm-256color"), clear=True):
            self.assertEqual(theme.color_mode(tty), "256")
        with mock.patch.dict(os.environ, clean_env(TERM="xterm"), clear=True):
            self.assertEqual(theme.color_mode(tty), "16")

    def test_force_and_tb_color_overrides(self):
        pipe = FakeStream(tty=False)
        with mock.patch.dict(os.environ, clean_env(TB_COLOR="truecolor"), clear=True):
            self.assertEqual(theme.color_mode(pipe), "truecolor")
        with mock.patch.dict(os.environ, clean_env(TB_COLOR="256"), clear=True):
            self.assertEqual(theme.color_mode(pipe), "256")
        with mock.patch.dict(os.environ, clean_env(FORCE_COLOR="1", COLORTERM="truecolor"), clear=True):
            self.assertEqual(theme.color_mode(pipe), "truecolor")
        tty = FakeStream(tty=True)
        with mock.patch.dict(os.environ, clean_env(TB_COLOR="0", COLORTERM="truecolor"), clear=True):
            self.assertEqual(theme.color_mode(tty), "none")

    def test_enable_windows_ansi_safe_noop(self):
        if sys.platform != "win32":
            self.assertTrue(theme.enable_windows_ansi())


class UsePrettyTests(unittest.TestCase):
    def test_flags_and_tb_format(self):
        pipe = FakeStream(tty=False)
        tty = FakeStream(tty=True)
        with mock.patch.dict(os.environ, clean_env(TERM="xterm-256color"), clear=True):
            with mock.patch.object(sys, "stdout", tty):
                self.assertTrue(theme.use_pretty("doctor"))
                self.assertFalse(theme.use_pretty("doctor", force_json=True))
            with mock.patch.object(sys, "stdout", pipe):
                self.assertFalse(theme.use_pretty("doctor"))
                self.assertTrue(theme.use_pretty("doctor", force_pretty=True))
        with mock.patch.dict(os.environ, clean_env(TB_FORMAT="json"), clear=True):
            with mock.patch.object(sys, "stdout", tty):
                self.assertFalse(theme.use_pretty("doctor"))
        with mock.patch.dict(os.environ, clean_env(TB_FORMAT="pretty"), clear=True):
            with mock.patch.object(sys, "stdout", pipe):
                self.assertTrue(theme.use_pretty("doctor"))

    def test_t3_and_opencode_safety(self):
        tty = FakeStream(tty=True)
        for env_key in ("T3CODE_THREAD_ID", "OPENCODE_SESSION_ID"):
            env = clean_env(TERM="xterm-256color", TB_FORMAT="pretty", **{env_key: "thread-abc"})
            with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(sys, "stdout", tty):
                for cmd in ("learn", "decision", "telemetry", "doctor", "setup"):
                    self.assertFalse(theme.use_pretty(cmd), f"{env_key} must force json for {cmd}")
                    self.assertTrue(
                        theme.use_pretty(cmd, force_pretty=True),
                        f"force_pretty should override for {cmd}",
                    )

    def test_standalone_agent_envs_force_json_on_tty(self):
        tty = FakeStream(tty=True)
        for env_key in (
            "CLAUDECODE",
            "CLAUDE_CODE_ENTRYPOINT",
            "CODEX_THREAD_ID",
            "CODEX_SANDBOX",
            "ANTIGRAVITY_AGENT",
            "ANTIGRAVITY_SESSION",
        ):
            env = clean_env(TERM="xterm-256color", **{env_key: "1"})
            with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(sys, "stdout", tty):
                self.assertFalse(theme.use_pretty("doctor"), f"{env_key} should force json")
                self.assertFalse(theme.use_pretty("setup"), f"{env_key} should force json for setup")
                self.assertTrue(
                    theme.use_pretty("doctor", force_pretty=True),
                    f"force_pretty should override {env_key}",
                )

    def test_is_interactive_pretty(self):
        tty_in = FakeStream(tty=True)
        tty_out = FakeStream(tty=True)
        pipe_in = FakeStream(tty=False)
        pipe_out = FakeStream(tty=False)
        with mock.patch.dict(os.environ, clean_env(TERM="xterm-256color"), clear=True):
            with mock.patch.object(sys, "stdin", tty_in), mock.patch.object(sys, "stdout", tty_out):
                self.assertTrue(theme.is_interactive_pretty())
                self.assertFalse(theme.is_interactive_pretty(force_json=True))
            with mock.patch.object(sys, "stdin", pipe_in), mock.patch.object(sys, "stdout", tty_out):
                self.assertFalse(theme.is_interactive_pretty())
            with mock.patch.object(sys, "stdin", tty_in), mock.patch.object(sys, "stdout", pipe_out):
                self.assertFalse(theme.is_interactive_pretty())
        with mock.patch.dict(os.environ, clean_env(TERM="dumb"), clear=True):
            with mock.patch.object(sys, "stdin", tty_in), mock.patch.object(sys, "stdout", tty_out):
                self.assertFalse(theme.is_interactive_pretty())
        with mock.patch.dict(os.environ, clean_env(TERM="xterm-256color", CLAUDECODE="1"), clear=True):
            with mock.patch.object(sys, "stdin", tty_in), mock.patch.object(sys, "stdout", tty_out):
                self.assertFalse(theme.is_interactive_pretty())
                self.assertTrue(theme.is_interactive_pretty(force_pretty=True))
        # Injected in_stream stays interactive unless json is forced
        with mock.patch.dict(os.environ, clean_env(TERM="dumb", ANTIGRAVITY_AGENT="1"), clear=True):
            self.assertTrue(theme.is_interactive_pretty(in_stream=io.StringIO("y\n"), out_stream=pipe_out))
            self.assertFalse(theme.is_interactive_pretty(force_json=True, in_stream=io.StringIO("y\n"), out_stream=pipe_out))

    def test_dumb_term_and_ci_rules(self):
        tty_out = FakeStream(tty=True)
        tty_in = FakeStream(tty=True)
        pipe_in = FakeStream(tty=False)

        with mock.patch.dict(os.environ, clean_env(TERM="dumb"), clear=True), mock.patch.object(sys, "stdout", tty_out):
            self.assertFalse(theme.use_pretty("doctor"))

        with mock.patch.dict(os.environ, clean_env(TERM="xterm-256color", CI="true"), clear=True):
            with mock.patch.object(sys, "stdout", tty_out), mock.patch.object(sys, "stdin", tty_in):
                self.assertFalse(theme.use_pretty("doctor"))
                self.assertTrue(theme.use_pretty("setup"))
            with mock.patch.object(sys, "stdout", tty_out), mock.patch.object(sys, "stdin", pipe_in):
                self.assertFalse(theme.use_pretty("setup"))


class PrimitivesTests(unittest.TestCase):
    def test_style_emits_verified_rgb_and_strip_ansi(self):
        tty = FakeStream(tty=True)
        with mock.patch.dict(os.environ, clean_env(COLORTERM="truecolor"), clear=True):
            styled = theme.style("tinderbox", "primary", bold=True, stream=tty)
            self.assertIn("\033[1;38;2;134;124;255m", styled)
            self.assertEqual(theme.strip_ansi(styled), "tinderbox")
        with mock.patch.dict(os.environ, clean_env(TERM="xterm-256color"), clear=True):
            styled256 = theme.style("ok", "success", stream=tty)
            self.assertIn("\033[38;5;47m", styled256)
            self.assertEqual(theme.strip_ansi(styled256), "ok")
        with mock.patch.dict(os.environ, clean_env(NO_COLOR="1"), clear=True):
            self.assertEqual(theme.style("plain", "primary", bold=True, stream=tty), "plain")

    def test_box_alignment_with_ansi_and_title(self):
        tty = FakeStream(tty=True)
        with mock.patch.dict(os.environ, clean_env(COLORTERM="truecolor"), clear=True):
            lines = [
                theme.kv("backend", "sqlite", stream=tty),
                theme.status_line("ok", "all checks passed", "0.4s", stream=tty),
                "short",
            ]
            for title in (None, "summary", "very long header title"):
                rendered = theme.box(lines, title=title, stream=tty)
                widths = [theme.visible_len(row) for row in rendered.splitlines()]
                self.assertEqual(len(set(widths)), 1, f"box widths mismatched for title={title!r}: {widths}")

    def test_box_wraps_long_lines_within_80_columns(self):
        tty = FakeStream(tty=True)
        long_plain = "this is a long summary sentence that clearly exceeds eighty terminal columns when wrapped inside a bordered box"
        long_token = "https://example.invalid/" + ("a" * 95)
        with (
            mock.patch.dict(os.environ, clean_env(COLORTERM="truecolor"), clear=True),
            mock.patch("shutil.get_terminal_size", return_value=os.terminal_size((80, 24))),
        ):
            lines = [
                theme.kv(
                    "backups",
                    "~/.local/share/tinderbox/backup/<timestamp> (only if anything is replaced)",
                    tone="muted",
                    stream=tty,
                ),
                long_plain,
                theme.style(long_token, "accent", stream=tty),
            ]
            rendered = theme.box(lines, title="setup plan", stream=tty)
            rows = rendered.splitlines()
            widths = [theme.visible_len(row) for row in rows]
            self.assertEqual(len(set(widths)), 1, f"box widths mismatched: {widths}")
            self.assertLessEqual(widths[0], 80, f"box overflowed 80 columns: {widths[0]}")
            self.assertGreater(len(rows), len(lines) + 2, "expected overlong lines to wrap")
            plain = theme.strip_ansi(rendered)
            self.assertIn("replaced)", plain)
            self.assertIn("bordered box", plain)

    def test_ascii_fallback_for_cp1252(self):
        cp = FakeStream(tty=False, encoding="cp1252")
        with mock.patch.dict(os.environ, clean_env(NO_COLOR="1"), clear=True):
            boxed = theme.box(["hello", "world"], title="info", stream=cp)
            self.assertTrue(boxed.startswith("+- info "))
            self.assertTrue(all(ord(c) < 128 for c in boxed))
            for fn_out in (
                theme.banner("tinderbox", "shared context", [("v", "0.2.0")], stream=cp),
                theme.status_line("ok", "claude", "ready", stream=cp),
                theme.status_line("err", "codex", "missing", stream=cp),
                theme.status_line("skip", "opencode", "skipped", stream=cp),
                theme.note("note", stream=cp),
                theme.hint("hint", stream=cp),
                theme.rule(20, stream=cp),
            ):
                self.assertTrue(all(ord(c) < 128 for c in fn_out), f"non-ascii in {fn_out!r}")

    def test_banner_section_badge_and_callouts(self):
        pipe = FakeStream(tty=False)
        with mock.patch.dict(os.environ, clean_env(NO_COLOR="1"), clear=True):
            b = theme.banner("tinderbox", "shared context", [("v", "0.2.0"), ("os", "linux")], stream=pipe)
            self.assertIn("// tinderbox", b)
            self.assertIn("shared context", b)
            self.assertIn("[v] 0.2.0", b)
            self.assertIn("[os] linux", b)
            self.assertEqual(theme.section("Setup", stream=pipe), "// setup")
            self.assertEqual(theme.badge("global", stream=pipe), "[global]")
            self.assertIn("[warn]", theme.warn("heads up", stream=pipe))
            self.assertIn("[err]", theme.err("failed", stream=pipe))


class PromptHelperTests(unittest.TestCase):
    def test_ask_confirm_io_and_monkeypatch(self):
        out = FakeStream(tty=False)
        self.assertTrue(theme.ask_confirm("continue", default=True, in_stream=io.StringIO("\n"), out_stream=out))
        self.assertFalse(theme.ask_confirm("continue", default=False, in_stream=io.StringIO(""), out_stream=out))
        self.assertFalse(theme.ask_confirm("continue", default=True, in_stream=io.StringIO("maybe\nn\n"), out_stream=out))
        with mock.patch("builtins.input", return_value="yes"), mock.patch.object(sys, "stdout", FakeStream(tty=False)):
            self.assertTrue(theme.ask_confirm("install", default=False, hint="safe to re-run"))

    def test_ask_choice(self):
        opts = [
            ("two-tasks", "after 2 separate tasks", "default conservative mode"),
            ("one-task", "after 1 task", "faster activation"),
            ("explicit-only", "explicit only", "manual rules only"),
        ]
        out = FakeStream(tty=False)
        self.assertEqual(
            theme.ask_choice("preference activation", opts, default=0, in_stream=io.StringIO("\n"), out_stream=out),
            "two-tasks",
        )
        self.assertEqual(
            theme.ask_choice("preference activation", opts, default=0, in_stream=io.StringIO("bad\n2\n"), out_stream=out),
            "one-task",
        )
        with mock.patch("builtins.input", return_value="explicit-only"), mock.patch.object(sys, "stdout", FakeStream(tty=False)):
            self.assertEqual(theme.ask_choice("preference activation", opts, default=0), "explicit-only")

    def test_ask_multi(self):
        opts = [
            ("claude", "claude code", "cli + plugin"),
            ("codex", "codex", "cli + plugin"),
            ("opencode", "opencode", "skills + rules"),
            ("antigravity", "antigravity", "skills + rules"),
        ]
        out = FakeStream(tty=False)
        # Keep pre-selected on enter
        self.assertEqual(
            theme.ask_multi("harnesses", opts, selected=["claude", "opencode"], in_stream=io.StringIO("\n"), out_stream=out),
            ["claude", "opencode"],
        )
        # Toggle 1 and 3 on a single line followed by enter (preserves option order)
        self.assertEqual(
            theme.ask_multi("harnesses", opts, selected=["claude"], in_stream=io.StringIO("1 3\n\n"), out_stream=out),
            ["opencode"],
        )
        # All and none via monkeypatched input
        with mock.patch("builtins.input", side_effect=["all", ""]), mock.patch.object(sys, "stdout", FakeStream(tty=False)):
            self.assertEqual(
                theme.ask_multi("harnesses", opts, selected=[]),
                ["claude", "codex", "opencode", "antigravity"],
            )
        with mock.patch("builtins.input", side_effect=["none", ""]), mock.patch.object(sys, "stdout", FakeStream(tty=False)):
            self.assertEqual(theme.ask_multi("harnesses", opts, selected=["claude"]), [])

    def test_ask_text(self):
        out = FakeStream(tty=False)
        self.assertEqual(
            theme.ask_text("mode", default="default", in_stream=io.StringIO("\n"), out_stream=out),
            "default",
        )
        self.assertEqual(
            theme.ask_text("mode", default="default", in_stream=io.StringIO("  custom \n"), out_stream=out),
            "custom",
        )
        # Secret with piped stdin falls back cleanly without getpass tty error
        with mock.patch.object(sys, "stdin", io.StringIO("postgres://localhost/db\n")), mock.patch.object(
            sys, "stdout", FakeStream(tty=False)
        ):
            self.assertEqual(theme.ask_text("connection string", secret=True), "postgres://localhost/db")

    def test_ask_text_secret_with_out_stream_uses_getpass_on_tty(self):
        tty_in = FakeStream(tty=True)
        tty_out = FakeStream(tty=True)
        pipe_out = FakeStream(tty=False)
        with (
            mock.patch.object(sys, "stdin", tty_in),
            mock.patch("getpass.getpass", return_value="postgres://u:supersecret@db/tb") as gp,
        ):
            val = theme.ask_text("postgres connection string", secret=True, out_stream=tty_out)
            self.assertEqual(val, "postgres://u:supersecret@db/tb")
            gp.assert_called_once()
            self.assertEqual(gp.call_args.kwargs.get("stream"), tty_out)
            self.assertNotIn("supersecret", tty_out.getvalue())

        with (
            mock.patch.object(sys, "stdin", tty_in),
            mock.patch("getpass.getpass", return_value="postgres://u:hidden@db/tb") as gp2,
        ):
            val2 = theme.ask_text("postgres connection string", secret=True, out_stream=pipe_out)
            self.assertEqual(val2, "postgres://u:hidden@db/tb")
            gp2.assert_called_once()
            self.assertNotIn("hidden", pipe_out.getvalue())


class RendererTests(unittest.TestCase):
    def setUp(self):
        self.stream = FakeStream(tty=False)
        self.env_patch = mock.patch.dict(os.environ, clean_env(NO_COLOR="1"), clear=True)
        self.env_patch.start()
        self.addCleanup(self.env_patch.stop)

    def test_overview_and_error(self):
        ov_new = theme.render_overview(version="0.2.0", configured=False, stream=self.stream)
        self.assertIn("shared context layer for your agents", ov_new)
        self.assertIn("tb setup", ov_new)
        self.assertIn("not set up yet", ov_new)

        ov_done = theme.render_overview(version="0.2.0", configured=True, stream=self.stream)
        self.assertIn("configured", ov_done)

        err_s = theme.render_error("missing config", hint_text="run tb setup", stream=self.stream)
        self.assertIn("[err] missing config", err_s)
        self.assertIn("run tb setup", err_s)

    def test_render_learn_variants(self):
        empty = theme.render_result("learn", "list", [], stream=self.stream)
        self.assertIn("no active preferences", empty)

        items = [
            {"key": "commit-style", "scope": "global", "rule": "short lowercase commits", "observations": 2, "explicit": 1, "active": True},
            {"key": "local-only", "scope": "abc123", "rule": "keep snapshots local", "observations": 1, "explicit": 0, "active": False},
        ]
        listed = theme.render_result("learn", "list", items, stream=self.stream)
        self.assertIn("commit-style", listed)
        self.assertIn("[global]", listed)
        self.assertIn("[project]", listed)

        hist = theme.render_result(
            "learn",
            "history",
            [{"id": 7, "key": "commit-style", "scope": "global", "rule": "short commits", "explicit": 1, "created": "2026-12-19", "undone": 0}],
            stream=self.stream,
        )
        self.assertIn("#7", hist)
        self.assertIn("[explicit]", hist)

        queued = theme.render_result("learn", "record", {"ok": True, "queued": "record", "reason": "offline"}, stream=self.stream)
        self.assertIn("queued record", queued)

        applied = theme.render_result("learn", "applied", [{"key": "commit-style", "rule": "short commits"}], stream=self.stream)
        self.assertIn("applied commit-style", applied)

        act = theme.render_result(
            "learn",
            "activity",
            [{"event": "retrieved", "key": "commit-style", "rule": "short commits", "created": "2026-12-19"}],
            stream=self.stream,
        )
        self.assertIn("[retrieved]", act)

    def test_render_doctor(self):
        payload = {
            "ok": False,
            "bridge": True,
            "sharing": True,
            "agents": {
                "claude": {"configured": True, "cli": True, "router": True, "mode": "default", "mode_current": True, "missing": [], "native": True},
                "codex": {"configured": True, "cli": True, "router": False, "mode": None, "mode_current": False, "missing": ["learn"], "native": False},
                "opencode": {"configured": True, "cli": False, "router": False, "mode": None, "mode_current": False, "missing": [], "native": False},
                "antigravity": {"configured": False, "cli": False, "router": False, "mode": None, "mode_current": False, "missing": [], "native": False},
            },
        }
        out = theme.render_result("doctor", None, payload, stream=self.stream)
        self.assertIn("claude", out)
        self.assertIn("router missing", out)
        # Configured harness missing both cli and router must be an error, not skipped
        opencode_line = next(line for line in out.splitlines() if "opencode" in line)
        self.assertIn("\u2717", opencode_line)
        self.assertIn("cli missing", opencode_line)
        self.assertIn("router missing", opencode_line)
        # Unconfigured harness shows skip + "not configured"
        ag_line = next(line for line in out.splitlines() if "antigravity" in line)
        self.assertIn("\u00b7", ag_line)
        self.assertIn("not configured", ag_line)
        self.assertIn("share bridge", out)

    def test_render_doctor_want_workflow_false_and_storage(self):
        payload = {
            "ok": True,
            "want_workflow": False,
            "agents": {
                "claude": {
                    "configured": True,
                    "cli": True,
                    "router": True,
                    "mode": None,
                    "mode_current": True,
                    "missing": [],
                    "native": False,
                },
                "codex": {
                    "configured": True,
                    "cli": True,
                    "router": False,
                    "mode": None,
                    "mode_current": True,
                    "missing": [],
                    "native": False,
                    "want_workflow": False,
                },
            },
            "storage": {
                "backend": "postgres",
                "reachable": False,
                "target": "postgres://user@db/tb",
                "error": "connection refused",
            },
        }
        out = theme.render_result("doctor", None, payload, stream=self.stream)
        self.assertNotIn("workflows outdated", out)
        claude_line = next(line for line in out.splitlines() if "claude" in line)
        self.assertIn("\u2713", claude_line)
        self.assertIn("router + skills ready", claude_line)
        self.assertIn("// storage", out)
        self.assertIn("postgres", out)
        self.assertIn("connection refused", out)

    def test_render_db_variants(self):
        st = theme.render_result(
            "db",
            "status",
            {
                "backend": "sqlite",
                "target": "~/.local/state/tinderbox/lessons.db",
                "reachable": True,
                "schema": 2,
                "spooled": 0,
                "rejected": 1,
                "rejected_lessons": [{"key": "x"}],
                "rows": {"lessons": 12, "usage": 40},
                "snapshot": "2026-12-19 04:00:00",
            },
            stream=self.stream,
        )
        self.assertIn("sqlite", st)
        self.assertIn("v2", st)
        self.assertIn("lessons", st)
        self.assertIn("rejected", st)

        self.assertIn("saved postgres connection", theme.render_result("db", "set", {"ok": True, "saved": "postgres://***@db", "backend": "postgres", "note": "kept local"}, stream=self.stream))
        self.assertIn("switched backend to sqlite", theme.render_result("db", "use", {"ok": True, "backend": "sqlite"}, stream=self.stream))
        mig = theme.render_result(
            "db",
            "migrate",
            {"ok": True, "dry_run": True, "source": "sqlite", "target": "postgres", "rows": {"lessons": 5}},
            stream=self.stream,
        )
        self.assertIn("dry run", mig)
        self.assertIn("5 rows", mig)
        gr = theme.render_result("db", "grant-reader", {"ok": True, "role": "reader", "views": ["usage_feed"]}, stream=self.stream)
        self.assertIn("reader", gr)

    def test_render_workflow_and_config_commands(self):
        # verify plan, ok, fail
        self.assertIn("verify plan", theme.render_result("verify", None, {"test": [["pytest"]]}, stream=self.stream))
        self.assertIn("0.5s", theme.render_result("verify", None, {"ok": True, "head": "abcdef1234567890", "checks": [{"group": "test", "seconds": [0.5], "median": 0.5, "spread": 0.0}]}, stream=self.stream))
        self.assertIn("exit 2", theme.render_result("verify", None, {"ok": False, "group": "lint", "exit": 2, "completed": []}, stream=self.stream))

        # handoff, review, evidence, share, bind
        ho = theme.render_result("handoff", None, {"branch": "feat/cli", "head": "1234567890ab", "next": "finish tests", "verified": "unit ok", "blocker": "none", "changed": [" M cli/theme.py"]}, stream=self.stream)
        self.assertIn("feat/cli", ho)
        self.assertIn("finish tests", ho)

        rv = theme.render_result("review", None, {"ok": True, "head": "1234567890ab", "scope": ["git", "diff"], "changed": ["M a.py"], "stat": " a.py | 2 +-", "limit": "Whitespace only"}, stream=self.stream)
        self.assertIn("diff & whitespace check", rv)

        ev = theme.render_result("evidence", None, {"head": "1234567890ab", "files": [{"name": "demo.png", "size": 2048, "sha256": "deadbeef12345678", "streams": [{"width": 1440, "height": 900}]}], "manifest": "m.json", "review": "check visually"}, stream=self.stream)
        self.assertIn("demo.png", ev)
        self.assertIn("1440x900", ev)

        sh = theme.render_result("share", None, {"url": "https://example.invalid/f/1", "size": 4096, "verified": True, "visibility": "public"}, stream=self.stream)
        self.assertIn("https://example.invalid/f/1", sh)

        bn = theme.render_result("bind", None, {"profile": "python"}, stream=self.stream)
        self.assertIn("python", bn)

        # config & setup
        cfg = theme.render_result(
            "config",
            "show",
            {
                "configured": True,
                "harnesses": ["claude", "codex"],
                "preferences": {"activation": "two-tasks", "default_scope": "global", "storage": "sqlite"},
                "defaults": {"deliver": True, "visual_qa": False},
                "packs": {"core_skills": True},
                "theme": "fl1nt",
            },
            stream=self.stream,
        )
        self.assertIn("claude, codex", cfg)
        self.assertIn("visual_qa", cfg)

        stp = theme.render_result(
            "setup",
            None,
            {
                "ok": True,
                "harnesses": ["claude"],
                "preferences": {"activation": "two-tasks"},
                "installed": [{"label": "router", "state": "ok", "detail": "written"}],
                "backup": "~/.local/share/tinderbox/backup/20261219-040000",
                "next": "run tb doctor",
            },
            stream=self.stream,
        )
        self.assertIn("setup complete", stp)
        self.assertIn("router", stp)
        self.assertIn("backup", stp)
        self.assertIn("20261219-040000", stp)

        # decision & telemetry
        dec = theme.render_result(
            "decision",
            None,
            [{"source": "preference:commit-style", "action": "changed", "target": "commit", "from": "Title", "to": "title", "status": "stored"}],
            stream=self.stream,
        )
        self.assertIn("preference:commit-style", dec)

        ti = theme.render_result("telemetry", "import", {"status": "stored", "imported": 3}, stream=self.stream)
        self.assertIn("3 row(s)", ti)
        te = theme.render_result("telemetry", "erase", {"ok": True, "erased": {"usage": 2, "decisions": 1}}, stream=self.stream)
        self.assertIn("usage: 2", te)
        tx = theme.render_result("telemetry", "export", [{"view": "usage", "key": "learn", "event": "read"}], stream=self.stream)
        self.assertIn("[usage]", tx)

        # generic fallback
        gen = theme.render_result("custom", "check", {"ok": True, "items": ["a", "b"]}, stream=self.stream)
        self.assertIn("// custom check", gen)
        self.assertIn("a, b", gen)


class HelpFormatterTests(unittest.TestCase):
    def _parser(self) -> argparse.ArgumentParser:
        p = argparse.ArgumentParser(prog="tb", description="agent toolkit", formatter_class=theme.FlintHelpFormatter)
        p.add_argument("--json", action="store_true", help="emit json output")
        p.add_argument("target", nargs="?", help="optional target")
        return p

    def test_colored_tty_and_plain_fallback(self):
        p = self._parser()
        tty = FakeStream(tty=True)
        with mock.patch.dict(os.environ, clean_env(COLORTERM="truecolor"), clear=True), mock.patch.object(sys, "stdout", tty):
            colored = p.format_help()
            self.assertIn("\033[", colored)
            plain = theme.strip_ansi(colored)
            self.assertIn("// usage", plain)
            self.assertIn("// options", plain)
            self.assertIn("--json", plain)

        pipe = FakeStream(tty=False)
        with mock.patch.dict(os.environ, clean_env(NO_COLOR="1"), clear=True), mock.patch.object(sys, "stdout", pipe):
            uncolored = p.format_help()
            self.assertNotIn("\033[", uncolored)
            self.assertIn("usage:", uncolored)
            self.assertIn("// options", uncolored)

        # Python 3.14+ argparse may emit its own ANSI codes before FlintHelpFormatter runs
        py314_raw = "\033[1;34musage:\033[0m tb [-h]\n\n\033[1;34moptions:\033[0m\n  \033[36m-h, --help\033[0m  show help\n"
        fmt = theme.FlintHelpFormatter("tb")
        with (
            mock.patch.dict(os.environ, clean_env(COLORTERM="truecolor"), clear=True),
            mock.patch.object(sys, "stdout", tty),
            mock.patch.object(argparse.RawDescriptionHelpFormatter, "format_help", return_value=py314_raw),
        ):
            rethemed = fmt.format_help()
            plain314 = theme.strip_ansi(rethemed)
            self.assertIn("// usage", plain314)
            self.assertIn("// options", plain314)
            self.assertIn("38;2;134;124;255", rethemed)


class StoreRedactTests(unittest.TestCase):
    def test_redact_uri_and_libpq_passwords(self):
        self.assertEqual(
            store.redact("postgres://alice:s3cr3t@db.example:5432/tb?sslmode=require"),
            "postgres://alice@db.example:5432/tb",
        )
        self.assertEqual(
            store.redact("host=db password='a b c' dbname=tb"),
            "host=db dbname=tb",
        )
        self.assertEqual(
            store.redact('host=db password="x y" dbname=tb'),
            "host=db dbname=tb",
        )
        self.assertEqual(
            store.redact(r"host=db PASSWORD='it\'s a \\ secret' user=alice dbname=tb"),
            "host=db user=alice dbname=tb",
        )
        self.assertEqual(
            store.redact('host=db password = "my \\"quoted\\" pass" dbname=tb'),
            "host=db dbname=tb",
        )
        self.assertEqual(
            store.redact("host=db password=plainsecret dbname=tb"),
            "host=db dbname=tb",
        )
        self.assertEqual(
            store.redact('host=db password=unq"uoted sslpassword=\'key secret\' dbname=tb'),
            "host=db dbname=tb",
        )
        self.assertEqual(
            store.redact('host=db password="my"pass sslpassword=rawpass dbname=tb'),
            "host=db dbname=tb",
        )
        # Non-secret key with an unclosed double quote must not swallow a following password=
        self.assertEqual(
            store.redact('dbname="demo password=REDACTION_TEST user=alice'),
            'dbname="demo user=alice',
        )
        # Unclosed single quote on a non-secret key drops the unterminated tail instead of leaking
        unclosed_nonsecret = store.redact("host=db dbname='unterminated password=LEAK")
        self.assertEqual(unclosed_nonsecret, "host=db")
        self.assertNotIn("LEAK", unclosed_nonsecret)
        # Unterminated quote must never leak trailing words
        redacted_unterminated = store.redact("host=db password='unterminated secret pass")
        self.assertEqual(redacted_unterminated, "host=db")
        self.assertNotIn("secret", redacted_unterminated)
        self.assertNotIn("pass", redacted_unterminated)
        self.assertEqual(store.redact("service=tinderbox"), "service=tinderbox")

    def test_ask_confirm_eof_returns_false_even_when_default_true(self):
        out = FakeStream(tty=False)
        self.assertFalse(
            theme.ask_confirm("ready to install?", default=True, in_stream=io.StringIO(""), out_stream=out)
        )

    def test_render_doctor_deleted_mode_shows_mode_missing(self):
        out = FakeStream(tty=False)
        with mock.patch.dict(os.environ, clean_env(NO_COLOR="1"), clear=True):
            rendered = theme.render_result(
                "doctor",
                None,
                {
                    "ok": False,
                    "agents": {
                        "claude": {
                            "configured": True,
                            "cli": True,
                            "router": True,
                            "native": True,
                            "want_workflow": True,
                            "missing": [],
                            "mode": "",
                            "mode_current": False,
                        }
                    },
                },
                stream=out,
            )
        self.assertIn("mode missing", rendered)
        self.assertNotIn("incomplete", rendered)

    def test_render_update_variants(self):
        out = FakeStream(tty=False)
        with mock.patch.dict(os.environ, clean_env(NO_COLOR="1"), clear=True):
            chk = theme.render_result(
                "update",
                None,
                {
                    "ok": True,
                    "action": "check",
                    "current": "0.2.0",
                    "latest": "0.2.1",
                    "update_available": True,
                    "url": "https://github.com/FlintSH/tinderbox/releases/tag/v0.2.1",
                },
                stream=out,
            )
            self.assertIn("update available", chk)
            self.assertIn("v0.2.0", chk)
            self.assertIn("v0.2.1", chk)

            upd = theme.render_result(
                "update",
                None,
                {"ok": True, "action": "updated", "current": "0.2.0", "latest": "0.2.1", "synced_setup": True},
                stream=out,
            )
            self.assertIn("updated tinderbox", upd)
            self.assertIn("synced skills and router", upd)

            skip = theme.render_result(
                "update",
                None,
                {"ok": True, "action": "skipped", "current": "0.2.0", "latest": "0.2.1", "reason": "dirty working tree"},
                stream=out,
            )
            self.assertIn("skipped update", skip)
            self.assertIn("dirty working tree", skip)


if __name__ == "__main__":
    unittest.main()
