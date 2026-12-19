# How Tinderbox works

The same managed block starts Claude Code, Codex, OpenCode and Antigravity.
The first two use the plugin. The other two load the same skills by symlink.
The personal example in [router/personal](../router/personal/flint.md) opts in
to `flint-mode`. Keep your own instructions below the managed block. Run
`scripts/install.sh --skills --cli --plugin --router --opencode --antigravity`
from a persistent checkout with Python 3.10+ and put `~/.local/bin` on PATH.
Existing installations should remove their old external playbook plugin in
each client and archive its rule sheets before running the installer.

## Shared startup

To put a selected engineering mode in the global instructions themselves, run
this from the persistent checkout after installing the CLI and skills.

```sh
TINDERBOX_MODE=flint-mode scripts/install.sh --router --opencode --antigravity
tb doctor
```

This copies the bundled mode body into a separate managed block on all four
clients. The next install refreshes each selected mode. Set `TINDERBOX_MODE=`
to remove the managed mode blocks. Personal instructions remain in place.
Sync excludes these blocks from both the core and personal exports.

If Codex uses a nonempty `AGENTS.override.md`, refresh it from the base file
using its owner’s normal process. The installer leaves overrides alone.
Doctor checks the effective router and mode contents and flags disagreements.
Start a fresh session to pick up changes. A passing check verifies files,
not whether a model followed them.

Run `tb learn list` in the project for current rules. Run `tb skill delivery`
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
Record the first correction and continue. A second independent task with the
same rule activates it globally. Explicit lasting preferences apply immediately.
User-scoped repository rules use `--project`. `tb learn history` shows IDs.
`tb learn undo ID` removes one observation from the count. `tb learn restore ID`
reinstates it. The CLI counts what agents record. It does not mine private chats.
The [registry](../lessons/registry.json) connects public examples to checks.
Private records, handoffs, receipts, hashes and comparison results live in
`~/.local/state/tinderbox`, outside the synced directories.
