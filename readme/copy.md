# README copy

Every word on the README panels comes from this file. Edit text under a
heading, then run `npm run render` in `readme/`. Markdown (code, links) is
fine in text that only appears in README.md. A value of TODO shows up on
the panel as a visible placeholder; NONE leaves that piece out. Blank lines split paragraphs.

## tagline
a shared context layer for your agents. teach it once, use it everywhere.

## pitch
i jump between claude code, codex, opencode and antigravity all day, from my phone as well as my desktop. re-explaining the same preferences to every harness gets old fast, and a green build tells me very little if i still have to check how a UI actually looks on a small screen.

i built tinderbox as an agent toolkit and shared context layer across all of my agents. at the center are **preferences** (a shared primitive that turns your corrections into rules every harness reads), paired with reusable skills, opinionated defaults you can make your own, and the `tb` cli.

it works with or without t3, across whatever harnesses you use (claude code, codex, opencode, antigravity: one, some, or all), on linux, macos and windows.

## preferences-intro
preferences are the core primitive in tinderbox. correct an agent and repeated rules become shared context across every harness you use, or mark explicit preferences to apply right away. everything stays local in sqlite by default (or in your own postgres).

## defaults-intro
tinderbox ships with a set of opinionated defaults aimed at getting agents to validate, test, and review their changes before handing off to you. every default is pre-filled in `tb setup` so you can keep what fits and turn off what doesn't.

<!-- One card per default: "Title: one line", or just a title. -->

## default-deliver
deliver the whole ask

## default-evidence
all frontend changes must be validated with demos prepared

## default-worktrees
agents must use isolated worktrees and not step on each other

## default-identity
always preserve product identity

## default-followthrough
follow any PR to completion, monitor CI and address reviews

## default-asked
only perform git actions when requested

## default-versions
always back everything in the repo being worked on and official docs

## flow-intro
every task goes through the same four layers. the rules and active preferences load first, the router figures out what kind of work it is, and the right skills take it from there.

## flow-always
the global rules and active preferences every session starts with, across whichever of claude code, codex, opencode and antigravity you use.

## flow-router
delivery owns the task end to end and hands ui, pr and media work to the skill built for it.

## flow-method
native workflows for fixes, features, measurements and reviews, backed by the tb command.

## flow-kits
narrow skills that load when an agent touches their area.

## inside-intro
NONE

## autosync-intro
this repo automatically updates when my agent setup changes.

## install-intro
this is built around how i work, so make it yours. `tb setup` shows every default up front so you can keep it, change it, or drop it. contributions welcome!

## install-notes
`tb setup` detects which harnesses you have installed (claude code, codex, opencode, antigravity), configures only the ones you pick, and moves anything it replaces to `~/.local/share/tinderbox/backup/<timestamp>/`. routing and config details are in [docs/ROUTING.md](docs/ROUTING.md).

to give an idea on how to build on top of tinderbox, i also publish my personal adjustments as a reference under [router/personal/flint.md](router/personal/flint.md).
