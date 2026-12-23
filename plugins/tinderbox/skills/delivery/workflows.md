# How we work

## Reproduce and replay

Start with the exact failing interaction or input. Record expected and observed
behavior, revision, relevant versions and the smallest command that reproduces
it. Verify it fails for the reported reason. Trace the first incorrect state
through its writers and readers. Fix the owner and remove conflicting examples.
Replay the same check, then an adjacent success case and a failure case.
When a production-only bug cannot be reproduced safely, use a sanitized
fixture and label what remains uncertain.

## Ship a narrow slice

Map entry points, shared components, permissions, stored data, clients and
downgrade paths. Get one real journey working before expanding scope. For a
change to an existing flow, compare the same states before and after. Keep
refactors behavior preserving with a characterization test. For a redesign,
identify a few features that make this product recognizable. Carry them through
loading, empty, error, success, narrow screens and alternate themes. Use
`ui-content` and `visual-qa`. Walk the whole flow with the keyboard and pointer.
When alternatives differ mainly in taste, prototype the consequential choice
and ask the user if the tradeoff is unresolved.

## Measure before and after

Fix a workload, dataset, hardware and cache state. Record units, sample count,
median and spread. Separate cold and warm runs. Trace the bottleneck, change
one thing, rerun the same workload and check the output for correctness.
For CI, separate queue time, execution and cache effects. For a UI stall,
record a trace of the interaction, inspect long tasks and repeat with the same
viewport. For leaks, repeat open/close cycles and measure retained resources.
Report inconclusive results when variance swamps the change. Never trade away
checks for a faster green build.

## Investigate

Answer the decision first. Inspect the nearest code and callers, check the
installed version, and compare competing explanations against the same
evidence. Separate observations, estimates and untested claims. For a read-only
request, stop at findings. For a content audit, inventory every requested
surface and state exactly which were exercised.

## Check the exact revision

Use `pr-follow-through`. Separate inline comments, overall reviews and CI.
A score on an older commit says nothing about the current one. Recheck after
a push. If a review lands after merge, trace each finding on the current base
before proposing a follow-up. For releases, inspect the actual release trigger,
last tag, migration path and user-visible changes. Match the repository's voice.
A request to prepare notes does not authorize publishing.

## Write down how to verify

A `verify` skill takes an agent with no context from a fresh checkout to a
checked result in the running product. Keep the file in
`.agents/skills/verify/SKILL.md` and link `.claude/skills/verify` to it, so
every client finds one copy. Base it on steps that worked, then follow it
literally from a clean state and fix whatever you had to improvise. Cover:

- starting and stopping the product with disposable data, on ports and storage
  that don't collide with other worktrees
- getting a signed-in test account, without real credentials
- the few journeys that must always work, and how to pick more from the diff
- what counts as a pass, and the evidence to report
- traps that have cost time before, each with its fix

Prove it can fail: break one covered behavior, confirm the steps catch it, then
revert. Put repeatable commands in `.tinderbox/project.json` as named groups, so
`tb verify` runs them and they change with the code. The skill points to that
file instead of repeating it.
