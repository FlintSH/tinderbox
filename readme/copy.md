# README copy

Every word on the README panels comes from this file. Edit text under a
heading, then run `npm run render` in `readme/`. Markdown (code, links) is
fine in text that only appears in README.md. A value of TODO shows up on
the panel as a visible placeholder; NONE leaves that piece out. Blank lines split paragraphs.

## tagline
My engineering toolkit for agents. Teach it once, test it everywhere.

## pitch
i work from my phone as well as my desktop. a video sitting on a dev vm is no good to me if i can't open it. a green build tells me very little about how a gallery looks on a small screen.

tinderbox is how i teach agents to finish the job. i keep the workflows i actually use, turn recurring mistakes into checks and run them against the same tasks across four clients.

## defaults-intro
tinderbox ships with a couple of different opinionated defaults. mainly aimed around giving agents the tools to validate, test, and review their changes before handing off to you.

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
every task goes through the same four layers. the rules load first, the router figures out what kind of work it is, and the right skills take it from there.

## flow-always
the global rules every session starts with, across claude code, codex, antigravity and opencode.

## flow-router
delivery owns the task end to end and hands ui, pr and media work to the skill built for it.

## flow-method
native workflows for fixes, features, measurements and reviews, backed by the tb command.

## flow-kits
narrow skills that load when an agent touches their area.

## inside-intro
NONE

## autosync-intro
this repo should automatically update when my agent setup changes.

## install-intro
this is built around my opinions, so please feel free to change anything that is different from how i work. contributions welcome!

## install-notes
skills install to `~/.agents/skills` (codex) and symlinks them to `~/.claude/skills` (claude code). Anything the installer replaces will move to `~/.local/share/tinderbox/backup/<timestamp>/`. routing details are in [docs/ROUTING.md](docs/ROUTING.md).

to give an idea on how to build on top of tinderbox, i also publish my personal adjustments as an example, which you can see as a reference under [router/personal/flint.md](router/personal/flint.md).
