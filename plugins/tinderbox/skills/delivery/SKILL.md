---
name: delivery
description: Carry a software task end to end, from an isolated worktree through implementation, verification and delivery to a resumable handoff. Use for substantial feature, bug-fix or refactor work, especially when the user hands off a task and expects a finished, verified result without supervising it.
---

# Delivery

The user gives the goal and the constraints, then expects a finished,
verified result without babysitting. Current instructions and repository rules
take precedence over everything below. The user's global instructions may add
personal specifics (machine limits, products, review bots, voice); follow them.

## Establish the task

1. Read the repository's AGENTS.md/CLAUDE.md, relevant architecture, package
   manifests and lockfile, and current Git status. Inspect the task's actual
   branch, base, issue, and any existing worktree before editing.
2. Identify observable acceptance criteria: behavior, configuration,
   compatibility, UI polish, test evidence, and the requested delivery method.
   Make reasonable reversible choices; ask only about consequential ambiguity.
3. Substantial unrelated tasks need isolated Git worktrees. Reuse a worktree the
   harness already made for this task. Do not switch or reset a shared checkout.
   If several agents intentionally share a worktree, agree on file ownership and
   one Git writer. Earlier requests to push to main do not authorize new pushes.

## Implement and verify

- Preserve the product's identity. Polish existing surfaces rather than
  redesigning them unless the task calls for a redesign.
- Check installed framework and API versions before using new APIs. Consult
  current official docs, or Context7 when installed, for unfamiliar or
  version-sensitive behavior.
- For platform targets (game servers, mobile OS versions, browser engines,
  runtimes), check compatibility against the build's actual target and the
  official API. Never test against production as a substitute for a dev instance.
- Look for the repository's own `verify` skill in `.agents/skills/verify/` or
  `.claude/skills/verify/`. Read the file directly if your skill list doesn't
  show it. It says how to start, sign in to and exercise this product, so follow
  it before inventing a setup. Fix a step that has gone stale as part of the
  task, and report it.
- Prefer the repository's test and build commands. Add meaningful regression
  coverage for behavior changes, then test affected integrations. For UI work,
  use `visual-qa` without being reminded.
- When you create UI, or are asked to clean up a screen's content, use the
  `ui-content` skill if it is installed: a content plan before building, then
  a read of every string on the rendered screen. It ships outside this plugin.
- Parallelize independent research and edits when useful, with clear ownership.
  Size concurrency to the machine: check CPU and memory before running more than
  one heavy build or render, or more than two browser sessions. Do not
  accumulate background servers or launch redundant agent swarms.

## Choose the method

Read the matching section of [workflows.md](workflows.md). Combine sections
only when the task needs them. Use the project's own tooling. If `tb` is
installed, inspect `tb verify --plan` and run the relevant checks in trusted
worktrees. Fix or report any stale check it names. Record gaps alongside results.

| Request | Method |
| --- | --- |
| Bug, crash, broken flow | Reproduce and replay |
| Feature, redesign or refactor | Ship a narrow slice |
| Slow UI, builds or uploads | Measure before and after |
| Audit, research or comparison | Investigate |
| PR, review follow-up or release | Check the exact revision |
| Correction or repeated manual step | Use `learn` |
| New or outdated `verify` skill | Write down how to verify |

## Finish

- Use `pr-follow-through` when the request includes a PR or review fixes.
- Commit, push, create releases, or merge only when the current task authorizes
  that action. Inspect the repository's release automation first; do not assume
  how releases are cut.
- Report actual outcomes: URLs, tested scenarios, evidence links, failures,
  and anything that genuinely needs the user's action. Do not say a preview,
  platform build, release, or review passed without checking it.
- If the repository has no `verify` skill and you had to work out how to run and
  check the product, offer to write one from what you just did. Don't add it
  unasked.
- Before a context reset or long wait, leave a concise handoff outside tracked
  source, e.g. the task's `.agent-artifacts/HANDOFF.md`. Include branch/worktree,
  objective, completed changes, commands/results, PR/head SHA, blockers, owned
  files, resource/session names, and the exact next action. Never include tokens.
- Stop only servers and browser sessions you own. Keep useful evidence and avoid
  deleting unrelated worktrees, caches, or user work.
