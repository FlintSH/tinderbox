# Tinderbox in T3 thread details

This opt-in frontend adds a **Tinderbox** section at the bottom of the
right-hand thread details card, including its popover on narrow windows.
It shows what tinderbox changed in the thread and what it drew on. It stays
hidden in threads with no tinderbox activity.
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

The section lists, in order:

- **Changes**: successful `tb decision` results, newest last. Each shows its
  preference or skill, the target, before and after (with a swatch when a value
  names a color), the note and when it happened. Select a preference change to
  see its rule. These are the agent's own words. Nothing checks them against
  the diff.
- **Learned**: preferences recorded in this thread by a successful
  `tb learn record`, with their state at the time: active, needing a repeat
  from another task, or undone. A later change elsewhere does not rewrite it.
- **Skills**: tinderbox skills the agent invoked, with a count. An outlined
  chip was only read, which may have been for inspection. Silent prompt
  injection, internal reasoning and other threads' work are not counted.
- **Preferences**: preferences applied without a recorded change, then the
  rest that `tb learn list` returned. Being returned does not mean being
  followed.

The section starts from activity already loaded, then fetches the visible
transcript and refreshes as tools finish. T3 can limit or omit history,
including on large threads; the section says so when a fetch fails. Select
the Tinderbox heading to collapse it. The choice is remembered. An empty
section is not proof the agent ignored a rule.

## Maintenance

Run `node --test integrations/t3/activity.test.mjs` and `scripts/check.sh`.
The builder adapts the compiled ThreadDetailsCard in a private copy. When
porting, check the scoped thread shell and projection hooks, the transcript
command and the card's React cache against the matching T3 source. Verify
draft, inline and popover views, navigation during a fetch, and the unavailable
history state before trusting another build.
