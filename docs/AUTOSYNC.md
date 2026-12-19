# Autosync

Autosync pushes to `main` of the repo it was installed from, so install it from
**your own fork** of tinderbox, never from a clone of someone else's.

The live setup on your machine is the source of truth. A systemd user timer pushes
it here so the repo never drifts.

```sh
scripts/install.sh --autosync          # once per machine; shows what it would publish and asks
scripts/autosync.sh --dry-run          # what the next run would commit
journalctl --user -u tinderbox-autosync
systemctl --user disable --now tinderbox-autosync.timer   # pause it
```

Every 10 minutes, `scripts/autosync.sh`:

1. Skips the run if anything in the watched paths changed in the last two
   minutes, so a skill a model is still writing is not committed half done.
2. Resets its own clone (`~/.local/share/tinderbox/autosync`) to `origin/main`.
   It never touches a checkout you are editing.
3. Runs `scripts/sync-from-vm.sh`, then `bin/tb verify`. A failed check
   (frontmatter, JSON, a token, an AI attribution line) blocks the push and
   shows up in the journal.
4. If skills changed, re-renders the README panels (`readme/render.mjs`,
   headless Chrome) so counts and lists stay right. A failed render is logged
   and the sync still ships.
5. Commits as `Sync <paths>` and pushes to `main`.

## Configure

`~/.config/tinderbox/env` (optional, sourced by the sync) sets
`TINDERBOX_PLUGIN_SRC` when you keep the plugin outside the repo,
`TINDERBOX_PATCH_SRC` for a folder of `*.patch` files to copy into
`upstream/patches/`, and `TINDERBOX_PERSONAL`.
Set `TINDERBOX_PERSONAL=<name>` only if you want your own rules (everything
outside the tinderbox block) published as `router/personal/<name>.md`; unset,
they stay on your machine. `TINDERBOX_REMOTE` (in the systemd unit) is the
repo autosync pushes to.

## What syncs

| Live path | Repo path |
| --- | --- |
| Any skill folder with a `SKILL.md` in `~/.agents/skills`, `~/.claude/skills`, `~/.codex/skills` | `skills/<name>/` |
| A pinned third-party skill whose live copy differs from upstream | `skills/<name>/` |
| `$TINDERBOX_PLUGIN_SRC/plugins/tinderbox`, when set | `plugins/tinderbox/` |
| the tinderbox block in `~/.claude/CLAUDE.md` / `~/.codex/AGENTS.md` | `router/core.md` |
| everything else in that file, only when `TINDERBOX_PERSONAL` is set | `router/personal/$TINDERBOX_PERSONAL.md` |
| enabled plugins, marketplaces, MCP server names | `upstream/installed.json` |

Skills are discovered, so a skill a model writes into `~/.agents/skills` shows
up here on the next run. Third-party skills named in `upstream/sources.json`
are skipped while they match their pinned upstream (with any overlay). Once
you change one, the whole live skill is published as `skills/<name>/` and the
README lists it as modified; `install.sh --upstream` then leaves it to
`--skills`. Revert it to upstream and `skills/<name>/` is removed. To keep a skill local, add its folder name to `sync.ignore` (in
the repo) or `~/.config/tinderbox/sync.ignore` (on the machine, for names you
would rather not publish at all). A skill removed from the machine is reported, not
deleted here.

Edits made only in the repo to a synced path are overwritten on the next run.
Change the live copy instead, or run `scripts/install.sh --skills` after
pulling. README, docs and scripts are repo-only and never overwritten.

## Releases

Every verified push to `main` cuts an automatic SemVer GitHub release
(`v0.2.0`, `v0.2.1`, `v0.3.0`) through `.github/workflows/release.yml`. The
workflow runs `bin/tb verify` first so broken commits are never released, and
uses a `release-main` concurrency group so rapid merges do not race. You can
also trigger it manually with `workflow_dispatch` and pick an explicit bump
(`auto`, `patch`, `minor`, or `major`). Include `[skip release]` in a commit
message to skip cutting a release for that push.

`scripts/release.sh` handles version calculation and safety checks
(`status`, `next-version`, `publish`). It refuses SHAs that are not on
`origin/main` or are already released, ignores older date-based `v2026.*` tags,
and scans custom notes files for anything that looks like a secret.

How the next SemVer tag is chosen:

- **First SemVer release**: uses the root `VERSION` file (for example `0.2.0`
  -> `v0.2.0`) when no prior SemVer tag exists on `origin/main`.
- **Explicit `VERSION` bump**: if `VERSION` at the target commit is strictly
  higher than the latest SemVer tag (for example bumping `VERSION` to `1.0.0`
  in a PR), that version is released directly (`v1.0.0`).
- **Minor bump**: chosen automatically when any commit subject since the last
  SemVer tag contains `[minor]` (case-insensitive), when a new skill file
  (`skills/*/SKILL.md` or `plugins/*/skills/*/SKILL.md`) is added, when the
  merged PR has a `minor` label, or when `TINDERBOX_BUMP=minor` is set.
- **Major bump**: chosen when the merged PR has a `major` label, when
  `TINDERBOX_BUMP=major` is set, or via an explicit `VERSION` file bump.
- **Patch bump**: default for all other changes reaching `main`.

By default `.github/workflows/release.yml` publishes directly with
`scripts/release.sh publish <SHA> --auto-notes` (GitHub generated release
notes). If you set the repository secret `TINDERBOX_RELEASE_WEBHOOK`, the
workflow posts `{"repo", "sha", "version"}` to that webhook instead and falls
back to `--auto-notes` if the POST fails.

Local autosync (`~/.config/tinderbox/env`) also continues to work with SemVer:

- `TINDERBOX_RELEASE=t3` plus `TINDERBOX_RELEASE_WEBHOOK=<url>`: autosync posts
  to a scheduled task with a webhook trigger. That run reads
  `scripts/release.sh status`, writes 2 to 6 bullets and runs
  `scripts/release.sh publish`. If the post fails, autosync falls back to
  `--plain` notes. Keep the webhook URL out of the repo; it works like a
  password.
- `TINDERBOX_RELEASE=plain`: release straight away using commit subjects.
- unset: leave releasing to `.github/workflows/release.yml`.
