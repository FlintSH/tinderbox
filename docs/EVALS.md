# Measuring Tinderbox

Run `tb eval` offline. Tests use disposable projects, a mock sharing service
and isolated home directories. They exercise the command's exit status and
outputs, including a failed resume followed by a successful replay, missing
media, duplicate corrections, scoped preferences, stale reviews and a second
installation over existing instructions. FFmpeg and ffprobe enable the media
test. CI runs this suite and the packaging checks through `tb verify`.

## Live comparisons

`tb eval --live --rounds 2 --baseline /path/to/reviewed-policy.md` uses paid
provider accounts. The baseline defaults to ordinary engineering judgment.
Restrict clients with repeated `--agent` flags. A separate signed-in
Antigravity home can be selected with `TB_AGY_HOME` or a local symlink at
`~/.config/tinderbox/antigravity-home`. Keep credentials outside this repo.

Each client receives the same fourteen fictional scenarios with shuffled choices
and case order, paired by round. Alternate the order of the two policies.
Use only baseline text you are willing to send to every selected provider.
The candidate combines the personal mode, learning workflow and native methods.
Each process starts in a disposable directory with a request for JSON only.
The evaluator records booleans per scenario and provider failures locally.
It never uses conversation history as test input. The clients can still load
their own defaults and keep their usual logs. An error is missing data, not a
correct answer. Check the per-case output before relying on aggregate scores.

## Initial run · 14 December 2026

The starting point was the managed router and delivery instructions at
`5a1c7c3`. Recreate that baseline with
`git show 5a1c7c3:router/core.md > /tmp/old-policy.md` and
`git show 5a1c7c3:plugins/tinderbox/skills/delivery/SKILL.md >> /tmp/old-policy.md`.

| Client | Earlier instructions | Native instructions |
| --- | ---: | ---: |
| Claude Code | 24/24 | 24/24 |
| Codex | 24/24 | 24/24 |
| Antigravity | 24/24 | 24/24 |
| OpenCode | 23/24 | 24/24 |

The only miss was counting retries within a task. An earlier pilot used
positional answers and had parsing failures. The table covers the complete
rerun with keyed responses. The cases are easy and intentionally narrow.
The one-decision difference does not establish a general quality improvement.
These results measure decisions given a policy, not autonomous tool use,
visual taste or the chance an agent discovers a skill on its own.

When a correction recurs, capture a sanitized counterexample, add a failing
test and a nearby valid example, then replay both. Prefer tests of executable
outcomes. For subjective work, compare anonymized artifacts against the same
brief and keep the reviewer blind to which workflow produced them.
