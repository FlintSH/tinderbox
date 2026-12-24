# How Tinderbox works

Tinderbox is an agent toolkit and shared context layer across Claude Code,
Codex, OpenCode and Antigravity. It works with or without t3, on Linux, macOS
and Windows, and lets you enable one, some, or all four harnesses.

The same managed block starts each configured harness. Claude Code and Codex
use the plugin; OpenCode and Antigravity load the same skills by symlink (or
copied directories when symlinks are unavailable). The personal example in
[router/personal](../router/personal/flint.md) opts in to `flint-mode`. Keep
your own instructions below the managed block.

## Cross-platform installation

Requires Python 3.10+ and Git.

- **Linux / macOS:** `curl -fsSL https://raw.githubusercontent.com/FlintSH/tinderbox/main/install.sh | sh`
  (clones into `~/.local/share/tinderbox/repo`, links `~/.local/bin/tb`, and
  launches `tb setup`; pass `--no-setup` to skip setup or `--defaults` to accept
  the stock config).
- **Windows (PowerShell):** `irm https://raw.githubusercontent.com/FlintSH/tinderbox/main/install.ps1 | iex`
  (clones into `%LOCALAPPDATA%\tinderbox\repo`, installs `tb.cmd`
  into `%LOCALAPPDATA%\tinderbox\bin`, updates user `PATH`, and launches
  `tb setup`; set `$env:TINDERBOX_NO_SETUP="1"` or pass `-NoSetup` to skip).
- **Python tooling (`uv` / `pipx`):** `uv tool install git+https://github.com/FlintSH/tinderbox.git && tb setup`
  (or `pipx install git+https://github.com/FlintSH/tinderbox.git && tb setup`).
- **Checkout script:** from a persistent checkout, `scripts/install.sh --setup`
  launches `tb setup`, and the legacy flags
  (`scripts/install.sh --skills --cli --plugin --router --opencode --antigravity`)
  remain supported for scripts and CI.

Existing installations should remove their old external playbook plugin in
each client and archive its rule sheets before running the installer.

## Setup and configuration (`tb setup`, `tb config`)

Run `tb setup` to configure tinderbox interactively (or `tb setup --defaults`
to accept all stock defaults without prompts). Settings are saved to
`~/.config/tinderbox/config.json` (mode `0600` on POSIX). Use `tb config show`,
`tb config path`, or `tb config reset` to inspect, locate, or reset settings,
and re-run `tb setup` whenever you want to change them.

`tb setup` lets you customize:

1. **Harnesses (subset supported):** detects installed CLIs and config folders
   for Claude Code (`~/.claude/CLAUDE.md`, `~/.claude/skills`), Codex
   (`~/.codex/AGENTS.md`, `~/.agents/skills`), OpenCode
   (`~/.config/opencode/AGENTS.md`, `~/.config/opencode/skills`) and
   Antigravity (`~/.gemini/config/AGENTS.md`, `~/.gemini/config/skills`). Pick
   one, several, or all four; unconfigured harnesses are left untouched.
2. **Preference rules:**
   - **Activation mode:**
     - `two-tasks` (default): activates a preference once the same rule is
       recorded across 2 independent tasks (explicit rules apply immediately).
     - `one-task`: activates a preference on the first recorded correction.
     - `explicit-only`: activates only preferences explicitly marked lasting
       with `--explicit`.
   - **Default scope:** `global` (default) or `project`. Override on any single
     `tb learn record` call with `--global` or `--project`.
   - **Storage backend:** local SQLite by default
     (`~/.local/state/tinderbox/lessons.db`), or your own Postgres via
     `tb db set postgres`.
3. **Opinionated workflow defaults:** all defaults are enabled by default and
   can be toggled individually (`deliver`, `visual_qa`, `worktrees`,
   `identity`, `pr_follow_through`, `git_asked`, `official_docs`, `ui_content`,
   `share_files`, `swarm`). When every default and preference setting matches
   stock, tinderbox installs [router/core.md](../router/core.md) verbatim. When
   customized, it renders a managed block with only the enabled rules and your
   selected preference policy. Anything replaced during setup is backed up
   under `~/.local/share/tinderbox/backup/<timestamp>/` across all OSes.
4. **Updates (`tb update`):** choose `notify` (default: checks GitHub Releases
   in the background at most once every 24 hours and prints a one-line hint in
   human terminals), `auto` (installs new SemVer releases automatically on clean
   installer checkouts and re-syncs configured skills and router rules), or
   `off` (manual `tb update` only). Set via `tb setup --updates notify|auto|off`.
   Background checks and auto-updates never run in JSON, piped, CI, or agent
   sessions, and never touch dirty or feature-branch dev checkouts. Run
   `tb update --check` to check immediately or `tb update` to upgrade now.

In interactive terminals, `tb` renders formatted terminal output. Pass `--json` (or
set `TB_FORMAT=json`) for machine-readable output in scripts and agents;
non-TTY pipes and machine-parsed agent sessions default to JSON automatically.

## Shared startup

To put a selected engineering mode in the global instructions themselves, run
this from a persistent checkout after installing the CLI and skills (or choose
a mode during `tb setup`):

```sh
TINDERBOX_MODE=flint-mode scripts/install.sh --router --opencode --antigravity
tb doctor
```

This copies the bundled mode body into a separate managed block on each
configured client. On first run, `tb setup` seeds any existing `tinderbox-mode`
block or `TINDERBOX_MODE` environment variable so your current mode is
preserved; you can change it with `tb setup --mode <name>` or clear it with
`tb setup --mode ""` (or set `TINDERBOX_MODE=` with `scripts/install.sh`).
The next install refreshes each selected mode. Personal instructions outside
the managed blocks remain in place. Sync excludes managed blocks from both the
core and personal exports.

If Codex uses a nonempty `AGENTS.override.md`, refresh it from the base file
using its owner's normal process. The installer leaves overrides alone.
`tb doctor` checks the configured harnesses, effective router and mode
contents, and flags disagreements. Start a fresh session to pick up changes.
A passing check verifies files, not whether a model followed them.

Run `tb learn list` in the project for current rules. It prints the rules alone,
since agents read it in every task. `--full` adds counts, IDs and checks. Run `tb skill delivery`
for the bundled instructions and workflows when native discovery is missing.
This command accepts bundled skill names only. It never takes a file path.

## From request to evidence

1. Read active preferences with `tb learn list`. Use the [native workflows](../plugins/tinderbox/skills/delivery/workflows.md)
   for defects, new behavior, investigation, performance and release work.
2. Run `tb verify --plan`. In a trusted checkout, `tb verify` runs every group.
   `tb verify tests --repeat 3` measures three passes of one group. Compare
   matching data, revisions and cache states, including failures.
3. For an app, run the real journey with disposable data. Inspect the actual
   screen. `tb evidence --ui narrow.png wide.png` expects 1x captures at up to
   600 and at least 1024 pixels. `tb evidence --video demo.mp4` checks decoding,
   duration and audio presence with FFmpeg. These are mechanical checks only.
4. `tb review` inventories local edits. `tb review --base origin/main` checks a
   branch diff. `tb review --repo OWNER/REPO --pr 42` reads checks and reviews
   via an authenticated GitHub CLI. Use the host's own PR tools when available.
5. `tb handoff --next "Replay resume" --verified "Unit tests" --blocker "Needs fixture"`
   records revision, status and next action. Run `tb handoff` to recall it.
6. Run `tb doctor --online` for local installation status and authenticated
   sharing tool discovery. It does not test inference or agent skill selection.

## Profiles

Project checks live in `.tinderbox/project.json` or in [profiles](../profiles).
Use `tb bind PROFILE` in a checkout to map its Git directory privately for all
worktrees. No product file changes. An explicit project file wins. Otherwise
the CLI detects Gradle, Maven or package scripts when no mapping exists.
Prefer the project file: it changes in the same commit as the commands it runs.
`tb verify` and `tb doctor` warn when a check uses a different package manager
from the repository, a missing package script or a deleted test file. Warnings
don't change the exit status.

A repository can also carry a `verify` skill in `.agents/skills/verify/` or
`.claude/skills/verify/` that explains how to run and exercise the product.
`delivery` and `visual-qa` follow it when present, and `tb doctor` shows whether
the current repository has one.
Each group is an array of argv arrays run in order at the repo root, for example
`{"tests":[["npm","test"]]}`. Inspect unfamiliar projects before running code.
For plugins, check the target server version and exercise startup and commands
on a disposable server separately. A build alone cannot prove runtime behavior.

## Sharing

Use the existing authenticated stdio bridge at `~/.config/flare-agent/flare-mcp`
or set `TB_FLARE_BRIDGE` to its executable path. The MCP connection needs upload
and file metadata access. The CLI uses curl and respects the account profile.
`tb share demo.mp4 --visibility private` requests owner-only access. Reuse
requires matching content, name and requested visibility. Verify the page
and recorded size before returning a URL. Check latest uploads before using
`--new` after an interrupted transfer. Never upload secrets.

## Corrections

Use [learn](../skills/learn/SKILL.md) with a stable task ID and canonical rule.
By default (`two-tasks` mode), record the first correction and continue; a
second independent task with the same rule activates it. In `one-task` mode,
the first recorded correction activates immediately. In `explicit-only` mode,
only preferences recorded with `--explicit` activate. Explicit lasting
preferences apply immediately in every mode.

Recorded preferences follow your configured default scope (`global` unless
changed to `project` by re-running `tb setup`; inspect with `tb config show`
or reset with `tb config reset`). Override per record with
`--project` or `--global`. `tb learn history` shows IDs. `tb learn undo ID`
removes one observation from the count. `tb learn restore ID` reinstates it.
Recording a preference prints existing rules on the same subject, from other
preferences and your global instructions. `tb learn overlaps` lists all of them.
It matches shared words, so it finds candidates to read, not proven conflicts.
The CLI counts what agents record. It does not mine private chats.
The [registry](../lessons/registry.json) connects public examples to checks.
Private records, handoffs, receipts, hashes and comparison results live in
`~/.local/state/tinderbox`, outside the synced directories.
