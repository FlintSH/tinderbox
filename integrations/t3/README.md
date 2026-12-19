# Tinderbox in T3 thread details

This opt-in frontend adds a **Tinderbox** section at the bottom of the
right-hand thread details card, including its popover on narrow windows.
It shows what tinderbox changed in the thread and its subagents, and what they
drew on. It stays hidden in threads with no tinderbox activity.
The normal Tinderbox installer, including `--all`, does nothing here.

## On each viewing desktop

1. Use a trusted T3 desktop archive. This adapter supports the exact
   `ChatView-C6x--GEW.js` bundle checked on Linux. It deliberately stops on a
   different build. Use a new destination for each build.
2. From the Tinderbox checkout, with Python 3, run the following. Replace
   the first argument with the path to the desktop's resources/app.asar or
   the corresponding extracted apps/server/dist/client directory.

   ```sh
   python3 integrations/t3/build.py /path/to/resources/app.asar \
     "$HOME/.local/share/tinderbox/t3-frontend"
   ```

   For an AppImage, run `/path/to/T3-Code.AppImage --appimage-extract resources/app.asar`
   in a temporary directory first. Use its `squashfs-root/resources/app.asar`.
   The builder copies only the web assets. It leaves the installed app alone.
3. Save unsent work. In T3 Desktop use **View → Use Custom Frontend…** or
   **Custom frontend → Configure…** in the command palette. Pick the printed
   folder. Review the code before **Trust and Use**. Custom frontends have
   the same access as the app. **View → Restore Bundled Frontend** reverses
   the choice. Rebuild against compatible assets after a desktop update.

Open a saved thread and show thread details. Tinderbox opens there. It reads the
selected environment's authenticated T3 transcript, using the same transport
as T3's thread attachment feature. No separate listener, API key, local
database access or copy of the remote preference store is needed. This
works when the project and Tinderbox are on another machine. It changes
only desktops that select this frontend. It does not change T3's hosted UI.

## On the machine running the agent

Existing activity needs no setup. For structured preference events, use a
checkout with the thread activity CLI installed on the agent host. Enable
it only for the account that runs the agent.

```sh
mkdir -p "$HOME/.config/tinderbox"
touch "$HOME/.config/tinderbox/thread-activity.enabled"
```

The agent needs T3CODE_THREAD_ID in its shell, or OPENCODE_SESSION_ID in
OpenCode, which tinderbox maps to the thread through T3's store. To enable
acknowledgements, add this to your **private** agent instructions, outside
any published router.

> Only in a T3 thread, with T3CODE_THREAD_ID set (OPENCODE_SESSION_ID
> in OpenCode) and the file
> ~/.config/tinderbox/thread-activity.enabled present, run `tb learn list`
> as a standalone command at the start of project work. When an active
> preference or a tinderbox skill concretely changed what you did, record
> it with `tb decision` as a standalone command, once per change, naming
> what it was and what it became, for example
> `tb decision preference:KEY --changed ui --from "green accent" --to "teal"`
> or `tb decision skill:NAME --removed copy --what "hero tagline"`. Use
> `--declined` with a `--note` when you deliberately did not follow one.
> Record only changes you made, not routine steps a skill always asks for.
> If a preference shaped the work without one concrete change, run
> `tb learn applied KEY` once instead. Never acknowledge rules just because
> they were listed. After recording, undoing or restoring a preference, run
> `tb learn activity` as a standalone command so the thread includes its
> activity summary.

The store stays on the agent host, or in your own Postgres; see
[docs/TELEMETRY.md](../../docs/TELEMETRY.md). The desktop reads the results
of these commands through T3. It never executes commands on your behalf.
People with access to the thread may see the returned preferences.
Removing the marker and the instruction stops future reporting. Saved
transcript entries remain. Skills are counted from T3's existing tool
records and require no extra agent work.

It works the same for every provider T3 runs. It reads the skill tools of
Claude Code and OpenCode, Read tools and `cat`-style reads of `SKILL.md`
(how Codex and Antigravity load skills), commands wrapped in `bash -lc` or in
`if … then`, and Antigravity's command output with its exit-code preamble and
CRLF line ends.

## Reading the evidence

The section has one entry for each preference and skill the thread and its
subagents drew on. How far an entry went decides how it shows:

- **Rows** changed something. A row names the preference or skill and puts its
  latest successful `tb decision` on one line: added, removed, chosen, declined,
  or changed to a new value, with a swatch when a value names a color. `+2`
  after it means two more changes. A preference recorded in the thread by a
  successful `tb learn record` also gets a row, with its state at the time:
  learned, needing a repeat from another task, or undone. A later change
  elsewhere does not rewrite it.
- **Chips** were used without a recorded change: skills the agent invoked, with
  `×2` for two calls, and preferences marked with `tb learn applied`. An
  outlined skill chip was only read, which may have been for inspection.
- **+N loaded** opens the preferences that `tb learn list` returned and nothing
  more. It reads **N preferences loaded** when no other preference shows. Being
  returned does not mean being followed.

Select an entry for the rest: each change in full with its note, target and
time, the rule behind a preference, how often a skill was called and read, and
who was behind it. One entry is open at a time.

Each entry comes from what tb printed. A result is matched to its command by
what it holds, so several tb calls in one command, a pipe through `grep`,
`head` or `tail`, a provider cutting long output, or a Python script printing
the rows still read. When nothing of the output is left, a `tb decision`,
`tb learn record` or `tb learn applied` is worked out from the command itself,
unless something says it failed: a failed exit, an error from tb, or a crash.
A failed write never shows. `--help` runs are not counted. The section warns
only about a write it can neither read nor work out, such as one whose key is
a loop variable. A lookup it could not read is not a warning.

These are the agent's own words. Nothing checks them against the diff. Silent
prompt injection, internal reasoning and other threads' work are not counted.
An empty section is not proof the agent ignored a rule.

### Subagents

A bot icon marks an entry that subagents are behind. Hover it for their names,
or open the entry: each change names the subagents that made it, and
`This thread` when the thread made the same change itself. A subagent started
by another is named by the path down to it, as in
`Audit uploads › Check contrast`. The same change from several subagents shows
once, with all of their names.

This covers the subagents of every provider, delegated tasks and tasks on
linked machines. Each subagent's transcript is read through T3 the same way as
the thread's, one at a time and only while the section is open. A finished
subagent is read once and kept. One that is still working is read again after
a minute, then less often while it records nothing new, up to every 16
minutes, and once more when it settles. The section follows subagents
three levels down and reads up to 60 of them, the most recent first. It says
so when it left some out or could not read one. A subagent on a linked machine
can be read only while this desktop is connected to that machine.

### What it reads and keeps

The section keeps a record of each thread it has shown: the activity it found
and the subagents it read. When a tool finishes, that one item is added to the
record and only the entry it changed is drawn again. Nothing else is read or
redrawn.

The whole transcript is read the first time a thread is opened. After that it
is read again only when the section cannot tell that it missed nothing: work
finished while the thread was not on screen and has left the items T3 keeps
loaded, or the thread was rolled back. T3 can limit or omit history, including
on large threads; the section says so when a read fails, and tries again
later.

The records live in the desktop's browser storage, in an IndexedDB database
named `tinderbox`, for the 400 threads and subagents seen most recently. A
thread opened again shows at once, also after a restart. They hold what the
section shows for threads you viewed: decisions, rules and the names of
skills and subagents. A build that knows other skills starts the store over.
Without storage the section works the same and reads each thread when it is
opened. To clear it, delete the `tinderbox` database under Application →
IndexedDB in the developer tools.

Select the Tinderbox heading to collapse it. The choice is remembered.
Collapsed, it reads nothing and counts only what it already has.

## Maintenance

Run `node --test integrations/t3/activity.test.mjs` and `scripts/check.sh`.
The builder adapts the compiled ThreadDetailsCard in a private copy. When
porting, check the scoped thread shell and projection hooks, the transcript
command and the card's React cache against the matching T3 source. Verify
draft, inline and popover views, a thread with subagents, navigation during a
fetch, and the unavailable history state before trusting another build.

Raise the number in `SIGN` in `sidebar.mjs` when a record is shaped differently
or items are read differently, so stored records from the build before are
dropped.
