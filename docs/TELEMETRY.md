# Telemetry

Telemetry answers two questions: which preferences and skills were used, and
what they made the agent do differently. It is private, off by default, and
stored next to your preferences in a database you can query, export or point
a dashboard at.

## Turning it on

On the machine that runs the agent:

```sh
mkdir -p ~/.config/tinderbox
touch ~/.config/tinderbox/thread-activity.enabled
```

The marker and a T3 thread are both required. T3 sets `T3CODE_THREAD_ID` for
Claude Code, Codex and Antigravity. OpenCode runs one server for every thread,
so its shell has `OPENCODE_SESSION_ID` instead, and tinderbox looks the thread
up in T3's store. Rows store the SHA-256 digest of the trimmed thread ID, never
the ID itself. Remove the marker
to stop all reads and writes for threads.

## What is recorded

**Usage** rows say something was used.

| Event | Source | Written by |
| --- | --- | --- |
| `retrieved` | preference | `tb learn list`, once per thread and observation |
| `applied` | preference | `tb learn applied KEY` or a preference decision, once per thread and observation |
| `recorded`, `undo`, `restore` | preference | the matching `tb learn` command, only on an actual change |
| `invoked` | skill | a skill tool call, imported from T3 |
| `read` | skill | a read of the skill's `SKILL.md`, imported from T3 |

Skill usage comes from T3, which records every tool call from Claude Code,
Codex, OpenCode and Antigravity in one store, so no client needs a hook.
`tb telemetry import` reads it, and `tb telemetry export` runs the import
first. The first import scans T3's history once, then only new items. Each
row's uid comes from the T3 item, so importing twice adds nothing, and an item
still running is picked up after it finishes. Only completed calls to a
tinderbox skill count.

Clients reach skills differently. Claude Code and OpenCode call a skill tool
(`invoked`). Codex and Antigravity read `SKILL.md` directly, with `cat` or a
Read tool (`read`), and Claude Code sometimes does too. Listing a skill or
searching for one doesn't count. A successful `tb skill NAME` also counts
as a read. A single command can read several skills. Repeated reads of the
same skill within one item produce one usage row. Changes to the importer
apply to new items and do not replay erased history.

An inline startup mode is available without a tool call. Its presence does
not generate a read or prove application. Check `tb doctor` for installation
drift. Compare distinct local threads created since each client's first
preference event, separating delegated work from user requests. A missing
baseline means coverage is unknown.

**Decision** rows say how it was used. The agent writes one per concrete change:

```sh
tb decision preference:no-green --changed ui --from "green accent #22c55e" --to "teal #14b8a6" --note "primary button"
tb decision skill:ui-content --removed copy --what "hero tagline" --note "restated the heading"
tb decision skill:visual-qa --added check --what "mobile capture at 390px"
tb decision preference:mobile-layout --declined ui --what "stacked nav" --note "desktop-only admin page"
```

- The source is `preference:KEY` for an active preference here, or
  `skill:NAME` for a skill tinderbox installs (its own, its plugin's and the
  pinned upstream skills). Anything else is refused.
- The action is one of `--changed`, `--added`, `--removed`, `--chose` or
  `--declined`, followed by a short lowercase target such as `ui`, `copy`,
  `commit`, `pr`, `media` or `check`.
- `--changed` needs `--from` and `--to`. The others take `--what`, which
  fills the side that makes sense: what was removed or declined, or what was
  added or chosen. `--declined` also needs a `--note` saying why.
- Each text is one line of up to 120 characters. Links, home paths and
  anything that looks like a secret are refused.
- A preference decision also counts as `applied`.

tinderbox adds the time, project digest, repository as `owner/name`, branch,
host name and client (`claude`, `codex`, `opencode` or `antigravity`). The
client is the provider T3 runs the thread on, read from T3's store with
`T3CODE_HOME` (default `~/.t3`), else detected from the environment. Set
`TB_CLIENT` to override both. No prompt, task text, command
line or file content is stored.

Decisions are the agent's own account. Nothing checks them against the diff.
An empty feed means nothing was recorded, not that a preference was ignored.

When telemetry is off, `tb decision` still validates and prints the row with
`"status": "off"`, so the same instruction works everywhere.

## Reading it

- `tb learn activity`: this thread's preference events, in order.
- `tb telemetry decisions`: this thread's decisions.
- `tb telemetry import`: bring new skill usage over from T3 now.
- `tb telemetry export [--view all|usage|decisions|stats] [--since 2026-12-01] [--format ndjson|json]`:
  rows from the stable views, one JSON object per line by default, each with
  a `view` field.

The views are the contract for anything that reads the database directly.
Tables behind them may change between schema versions.

| View | Rows |
| --- | --- |
| `usage_feed` | every usage event, with the preference rule and scope when there is one |
| `decisions_feed` | every decision, with the preference rule and scope when there is one |
| `source_stats` | per preference or skill: retrieved, applied, invoked, reads and decision counts, threads and last use |

## Where it is stored

By default everything lives in one SQLite file,
`~/.local/state/tinderbox/lessons.db`, together with the preferences. Open it
read-only from another program with `file:...lessons.db?mode=ro`. An earlier
`thread-activity/events.db` is imported into it once and renamed to
`events.db.migrated`.

That file is current only while SQLite is the store. On Postgres, see
[Reading it from another program](#reading-it-from-another-program).

### Postgres

tinderbox can use a Postgres database you run instead. It needs psycopg 3,
which tinderbox looks for in its own environment or in
`~/.local/share/tinderbox/venv`:

```sh
python3 -m venv ~/.local/share/tinderbox/venv
~/.local/share/tinderbox/venv/bin/pip install 'psycopg[binary]'
```

Then save a connection string. It is read from standard input, never from the
command line:

```sh
tb db set postgres          # prompts, or reads one line from a pipe
tb db status
```

- The string is saved to `~/.config/tinderbox/database.url` with mode 0600.
  `TINDERBOX_DATABASE_URL` overrides it for one process. A libpq service name
  (`service=tinderbox`) or a `PGPASSFILE` keeps the password out of tinderbox.
- Tables and views live in a `tinderbox` schema, created on first use.
- If local SQLite is empty or Postgres already has data, `set` switches to
  Postgres right away. Otherwise it keeps SQLite and asks you to migrate.
- Several machines can share one database. Each row carries its host name.
- `tb db use sqlite` and `tb db use postgres` switch without copying anything.

For a dashboard, create a role in Postgres and let it read only the views:

```sh
tb db grant-reader dashboard_reader
```

#### Reading it from another program

`lessons.db` stops changing once Postgres is the store: a migration renames
it to a backup, and `tb db use postgres` leaves it as it was. Point a program
that read the file at the `tinderbox` schema instead. `tb db status` prints
the backend in use.

For the preferences alone there is a local copy that needs no connection,
`~/.local/state/tinderbox/lessons-snapshot.json`. It is
`{"saved": "<UTC time>", "lessons": [...]}`, and each row has `id`, `key`,
`rule`, `scope`, `explicit`, `proof` and `undone`. It lists every observation
that has not been undone, one row for each task a preference was recorded in.
[Corrections](ROUTING.md#corrections) says which preferences that makes
active.

The snapshot is kept only while Postgres is the store. A migration writes it,
and so does every `tb learn` command that succeeds against Postgres, other
than `activity`. Each save renames a new file over the old one, so to react
to a change, watch the folder: a watch on the file itself keeps following the
one that was replaced.

#### When Postgres is unreachable

The connection attempt gives up after 2 seconds. After a failure, commands
skip Postgres for a minute instead of waiting again.

- `tb learn list` and `applied` answer from a snapshot saved after every
  successful command, and say so on standard error.
- `tb learn record`, `undo` and `restore` are queued and print
  `"queued": "<action>"`. A record that conflicts with a rule in the snapshot
  is refused right away. `history` fails.
- Usage and decisions are queued.

The queue is `~/.local/state/tinderbox/spool.jsonl`. The next command that
reaches the database replays it in order. An entry that still fails for a
reason other than a connection problem, such as a rule that now conflicts,
moves to `spool-rejected.jsonl`. A rejected preference change is reported on
standard error, and `tb learn list` and `history` keep saying so until you
read the details with `tb db status` and clear them with
`tb db status --clear-rejected`. `tb db status` shows both counts. SQLite uses
the same queue when the database is busy, so telemetry is never dropped for a
lock.

### Migrating

```sh
tb db migrate --to postgres --dry-run
tb db migrate --to postgres
```

Migration replays the queue first and refuses if anything is left. It holds
the SQLite write lock from the copy until the file is renamed, and reports
any rows a command that had already opened the file wrote to the backup. It copies
every table in one transaction, keeping IDs, and compares a checksum of each
table before committing. The target must be empty or already hold exactly the
same rows. After a move to Postgres the SQLite file is renamed to
`lessons-<time>.db` as a backup. tinderbox does not write to the backup again,
so a program that read `lessons.db` has to
[change with it](#reading-it-from-another-program). `tb db migrate --to sqlite`
copies back into a fresh local file and leaves the Postgres data in place.

## Erasing

```sh
tb telemetry erase --thread     # this thread
tb telemetry erase --project    # this repository, every thread
tb telemetry erase --all --yes  # all usage and decisions, and their queued rows
```

Erasing never touches preferences or queued preference changes. Use
`tb learn undo` for those. Erased skill usage isn't imported again: the import
only reads T3 items newer than the last one it saw.
