# README copy

Every word on the README panels comes from this file. Edit text under a
heading, then run `npm run render` in `readme/`. Markdown (code, links) is
fine in text that only appears in README.md. A value of TODO shows up on
the panel as a visible placeholder; NONE leaves that piece out. Blank lines split paragraphs.

## tagline
a shared context layer for your agents. teach it once, use it everywhere.

## pitch
i got tired of giving every coding agent the same corrections over and over. so i built tinderbox, an agent toolkit and shared context layer that works across your tools.

the more you use agents with tinderbox installed, the more they learn how you like things done and hit your standards on the first try.

## install-intro
hand this prompt to your agent, or run one command yourself.

## install-notes
`tb setup` detects your agents, walks through preferences, storage and workflow defaults (hit enter to keep any default, or pass `--defaults`), and backs up anything it replaces to `~/.local/share/tinderbox/backup/<timestamp>/`.

## preferences-intro
a **preference** is something you want your agents to remember, like keeping commit messages short or checking ui changes in a real browser.

## defaults-intro
all 10 workflow defaults ship on. keep what fits, turn off what doesn't.

## flow-intro
here's what happens from prompt to verified result when tinderbox is wired in.

## flow-always
your global rules and active preferences (`tb learn list`), loaded at session start across whichever agents you use.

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
