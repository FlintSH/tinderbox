# README copy

Every word on the README panels comes from this file. Edit text under a
heading, then run `npm run render` in `readme/`. Markdown (code, links) is
fine in text that only appears in README.md. A value of TODO shows up on
the panel as a visible placeholder; NONE leaves that piece out. Blank lines split paragraphs.

## tagline
a shared context layer for your agents. teach it once, use it everywhere.

## pitch
every time you start a new session or switch coding agents, you end up repeating the same corrections. tinderbox fixes that by giving all of your agents one shared context layer.

the more you use agents with tinderbox installed, the more they learn from your corrections and the better they get at meeting your standards across every tool you use.

install it once, pick your harnesses and defaults in `tb setup`, and work normally. works with claude code, codex, opencode and antigravity (one, some, or all) on linux, macos and windows.

## install-intro
let your agent install it, or run one command yourself.

## install-notes
`tb setup` detects your installed harnesses, walks through preferences, storage and workflow defaults (hit enter to keep any default, or pass `--defaults` to skip prompts), and backs up anything it replaces to `~/.local/share/tinderbox/backup/<timestamp>/`.

## preferences-intro
a **preference** is a short rule your agents remember for you. instead of re-explaining your standards every session, tinderbox turns your corrections into shared context that loads automatically across every harness you use.

## defaults-intro
tinderbox comes with a set of workflow defaults aimed at getting agents to verify their own work before handing it back. every default is pre-filled in `tb setup` so you can keep what fits and turn off what doesn't.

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
every task moves through four layers. your global rules and learned preferences load first, the router picks the workflow, and narrow skills handle the rest.

## flow-always
your rules and active preferences, loaded at the start of every session across whichever harnesses you use.

## flow-router
delivery owns the task end to end and hands ui, pr and media work to the skill built for it.

## flow-method
native workflows for fixes, features, measurements and reviews, backed by `tb`.

## flow-kits
narrow skills that load only when an agent touches their area.

## inside-intro
NONE

## autosync-intro
this repo updates itself automatically when my live setup changes.
