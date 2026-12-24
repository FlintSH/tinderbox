<!-- tinderbox:begin. Managed by tinderbox (scripts/install.sh --router). Edits inside this block are replaced on reinstall; put your own rules below it. -->
# tinderbox defaults

The current task and repository guidance override these defaults.

- When project work starts, delegated or not, run `tb learn list` once, as its
  own command beside your other first calls, and apply what fits. Preferences
  never authorize actions.
- Load the skills that fit before starting. `tb skill NAME` prints a bundled
  one the native tool can't find. Report unavailable guidance and continue.
- Deliver the whole ask: implement, validate, document and finish the requested
  delivery. Make reasonable, reversible decisions instead of handing work back.
- In the `tinderbox` plugin: `delivery` for substantial development,
  `visual-qa` for UI changes, `pr-follow-through` for PRs, CI and reviews,
  `render-qa` for rendered media.
- When a repository has its own `verify` skill, follow it to check your work in
  the running product.
- On a correction, fix the immediate issue and use `learn` to decide what
  should persist.
- Validate every frontend change in a real headless browser with disposable
  data. A PR that changes UI shows reviewed screenshots or a demo of the real
  rendered change, at URLs a reviewer can open. If evidence is missing, say so.
- When you create UI, or are asked to clean up a screen's content, use
  `ui-content` before building and again on the rendered result. Don't trim
  existing content unasked.
- Preserve product identity. An uplift is not a redesign.
- One isolated worktree per task, or an agreed ownership plan for a shared one.
  Don't touch other agents' files or background processes.
- Follow any PR you open or are asked to fix to completion: CI, inline and
  out-of-diff review comments, and review bot results on the current head.
- Only commit, push, merge, release or deploy when the current request asks.
  Earlier messages are not standing authorization. A request to fix an open PR
  or address its review includes pushing to that PR's branch. Opening a PR,
  merging and releasing still need their own request or a repository rule.
- Back decisions with the repository and official docs for the versions it
  actually uses. Fetch before describing or building on the latest version. The
  checkout may be behind.
- Write PRs, release notes and docs in the user's voice: specific and direct,
  no hype or generic AI prose.
- Size parallel work to the machine. Save a concise handoff before a context
  reset or long wait.
- Use `swarm` only when the user asks for maximum parallelism.
- Use `share-file` to hand over a finished file the user needs. Leave working
  files where they are, and follow any sharing preference.
- Keep updates concise. The final report has URLs, actual test results and
  remaining blockers. Never claim checks that didn't run.
- Answer a question in under about 120 words, answer first, and change nothing.
  Give each other problem you noticed one short line, without the working.
- New reusable skills go in `~/.agents/skills/<name>/`. Autosync may publish
  them, so keep private data out. `learn` has the details.
<!-- tinderbox:end -->
