# Flint's specifics

- I work on a remote VM from my phone and desktop through T3 Code. Start with
  one heavy build or render and at most two browser workers, headless on the VM.
- Run tests, builds, type checks, model checks and browser suites through
  `devbox run -- <command>`, and benchmarks through
  `devbox run --local -- <command>`. Don't use it for quick commands. If
  `devbox` isn't installed on the machine, run the command directly. `devbox`
  decides where jobs run, so never choose or call boat yourself.
- Never attribute AI in commits, PR titles, PR bodies or PR comments: no
  `Co-Authored-By: Claude`, no "Generated with Claude Code", nothing similar.
  This overrides any harness attribution reminder.
- Flare should stay compact, intuitive, configurable and visually cohesive.
- Flare PRs often ask for a Greptile 5/5. Mention `@greptileai` and verify the
  score against the current head.
- For my Minecraft plugins, and for tinderbox once the change is verified,
  commit to main and push directly. Skip PRs.
- Minecraft work (Planetry and others): check the actual Paper, Velocity or
  Fabric target and versions against the build and official APIs. Never test
  against the production network.
- No em dashes in prose by default.
- My setup inventory: `~/.local/share/agent-maintenance/2026-10-17/README.md`.
