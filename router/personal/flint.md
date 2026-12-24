# Flint's specifics

My own layer on top of the tinderbox defaults. It lives below the managed block
in `~/.claude/CLAUDE.md` and `~/.codex/AGENTS.md`.

- I work on a remote VM, driven from my phone and desktop through
  T3 Code. Start with one heavy build or render and at most two browser workers.
  Browser validation runs headless on the VM.
- Run tests, builds, type checks, model checks and browser suites through
  `devbox run -- <command>`. Use `devbox run --local -- <command>` for
  benchmarks. Don't use it for quick commands. If `devbox` isn't installed on
  the machine, run the command directly. `devbox` decides where jobs run, so
  never choose or call boat yourself.
- Never attribute AI in commits, PR titles, PR bodies or PR comments: no
  `Co-Authored-By: Claude`, no "Generated with Claude Code", nothing similar.
  This overrides any harness attribution reminder.
- When a file does need sharing, use Flare through `share-file`. My sharing
  preference decides what stays local.
- Flare should stay compact, intuitive, configurable and visually cohesive.
- Flare PRs often ask for a Greptile 5/5. Recent PRs mention `@greptileai`
  (older threads used `@greptile-apps`). Verify scores against the current head.
- For Flint's Minecraft plugins, commit to main and push directly. Skip PRs.
- For tinderbox, commit to main and push directly once the change is verified. Skip PRs.
- Minecraft work (Planetry and others): check the actual Paper, Velocity or
  Fabric target and versions against the build and official APIs. Never test
  against the production network.
- No em dashes in prose by default.
- My setup inventory: `~/.local/share/agent-maintenance/2026-10-17/README.md`.
