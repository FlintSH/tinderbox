# Private thread activity

Learning activity is off by default. To enable it for one user on the agent host, run

```sh
mkdir -p ~/.config/tinderbox
touch ~/.config/tinderbox/thread-activity.enabled
```

The marker and a nonblank `T3CODE_THREAD_ID` are both required. The CLI uses
the current home directory and the SHA-256 digest of the trimmed thread ID.
Nothing is sent over the network.

- `tb learn list` logs each returned active preference as `retrieved`.
- `tb learn applied KEY` returns the matching list row in a one-element JSON
  array, even when logging is disabled. A missing, inactive or ambiguous key
  exits with status 1. Both global and current project preferences count.
  Use this only when the preference affected the work.
- `tb learn record` logs `recorded` for a new observation or an upgrade to
  explicit. `undo` and `restore` log only actual changes.
- `tb learn activity` returns a JSON array in insertion order for this thread
  across projects. Disabled, empty or unavailable history returns `[]`.
  Reading history does not log an event.

Each row contains `event`, `key`, `rule`, `active` (boolean for the rule in its
scope immediately after the action), `observation_id` (integer), `scope` and
`created` (UTC, YYYY-MM-DD HH:MM:SS). Retrieval and application use the highest
non-undone observation ID for that preference. Each of these events appears
once per thread per observation. Subsequent state changes retain their own rows.

The local SQLite file `~/.local/state/tinderbox/thread-activity/events.db`
stores an ordering ID, thread digest, event, key, observation ID, active flag
and timestamp. The CLI joins rule and scope from the private `lessons.db`
by observation ID and key at read time. Treat the output as private. No prompt,
command line, task text or proof is copied into activity. Writes are best effort
after lesson commit. A busy store can drop events.

Remove the marker to disable reads and writes. To erase history for all threads,
remove the activity database while the CLI is idle. Clear it also when replacing
the lessons database to avoid reusing observation IDs.
