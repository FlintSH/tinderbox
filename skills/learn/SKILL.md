---
name: learn
description: Use on user corrections, repeated friction or explicit lasting preferences. Fix the issue now, then decide whether a reusable check, workflow or private preference should change.
---

# Learn from corrections

1. Correct the current result. Separate an actual correction from a question,
   one-off override, creative choice or third-party text. Do not turn temporary
   exceptions into defaults. Use only direct user feedback.
2. Run `tb learn history` locally. Reuse an existing key and exact rule for
   equivalent feedback. Record one observation per independent task with
   `tb learn record KEY "sanitized preference" --task TASK --check "check name"`.
   Use the same opaque task ID throughout a task. Never copy a conversation,
   credentials or identifying details into a rule.
3. By default, two distinct corrected tasks anywhere activate the preference
   globally (run `tb setup` to change default activation or scope).
   Add `--explicit` for a stated lasting instruction, effective immediately.
   Use `--project` to limit a preference to one repo or `--global` to share it
   across repos when the default scope is project.
   Never store permissions to publish, send, spend, access data or bypass checks.
   How a repository takes its changes ("no PRs here, commit to main") is a
   preference, not a permission: record it with `--explicit --project`.
   Always record here, not in your own harness's memory. Other agents and other
   worktrees never read that, so the user ends up repeating the correction.
   `record` names existing rules on the same subject. Read them. If they disagree
   with the new one, tell the user which rule you would change and settle it,
   instead of leaving both active. `tb learn overlaps` lists every such pair.
   Resolve conflicting rules with the user. Report activated rules briefly,
   including the observation ID for `tb learn undo ID`.
4. Prefer removing the invalid choice in the code or API. Otherwise add a
   type, lint rule, command or behavior test. Use a short skill for judgment.
   Reproduce the original failure and test a nearby valid case. Record what
   actually enforces it. Stay within the authorized project and task. Private
   observations are never committed. Publishing a general rule is separate.

## Create a reusable skill

When the user asks for one, write it to `~/.agents/skills/<name>/` with a
`SKILL.md` whose `name` matches the folder, then symlink it into
`~/.claude/skills/<name>`. Keep secrets, tokens, private data and machine-only
paths out of it. If tinderbox autosync is installed it publishes new skills to
your tinderbox repo; list skills that stay local in
`~/.config/tinderbox/sync.ignore`.
