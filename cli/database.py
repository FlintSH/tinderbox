"""`tb db`: choose the backend, check it and move data between SQLite and Postgres."""

import getpass
import sys
import time

import store


def register(parser):
    cmds = parser.add_subparsers(dest="action", required=True)
    p = cmds.add_parser("status", help="backend, schema version, and queued writes")
    p.add_argument(
        "--clear-rejected",
        action="store_true",
        help="forget queued changes that could not be applied, after reading them",
    )
    p = cmds.add_parser(
        "set", help="save a postgres connection string read from stdin, never argv"
    )
    p.add_argument("backend", choices=["postgres"])
    p = cmds.add_parser("use", help="switch backends; stored data is kept")
    p.add_argument("backend", choices=["sqlite", "postgres"])
    p = cmds.add_parser("migrate", help="copy every table to the other backend")
    p.add_argument("--to", required=True, choices=["sqlite", "postgres"])
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="preview the migration without writing",
    )
    p = cmds.add_parser(
        "grant-reader", help="let an existing postgres role read the stable views"
    )
    p.add_argument("role")


def run(args):
    return {
        "status": status,
        "set": set_url,
        "use": use,
        "migrate": migrate,
        "grant-reader": grant_reader,
    }[args.action](args)


def status(args):
    url = store.target()
    result = dict(
        backend="postgres" if url else "sqlite",
        target=store.redact(url) if url else str(store.SQLITE).replace(
            str(store.Path.home()), "~"
        ),
        configured_postgres=store.redact(store.configured_url()),
        spooled=store.spooled(),
        rejected=store.spooled(store.REJECTED),
    )
    lessons = store.rejected_lessons()
    if lessons:
        result["rejected_lessons"] = lessons
    if args.clear_rejected:
        store.clear_rejected()
        result["cleared"] = result["rejected"]
        result["rejected"] = 0
    try:
        db = store.open_postgres(url, force=True) if url else store.open_sqlite()
        try:
            store.ensure_schema(db)
            store.flush(db)
            result.update(
                reachable=True,
                schema=store.schema_version(db),
                rows={t: count(db, t) for t in store.TABLES},
                spooled=store.spooled(),
            )
        finally:
            db.close()
    except store.Unavailable as error:
        result.update(reachable=False, error=str(error))
    snapshot = store.load_snapshot()
    if snapshot:
        result["snapshot"] = snapshot["saved"]
    return result


def count(db, table):
    return db.one(f"SELECT count(*) AS n FROM {table}")["n"]


def read_url():
    if sys.stdin.isatty():
        return getpass.getpass("Postgres connection string: ").strip()
    return sys.stdin.readline().strip()


def set_url(args):
    url = read_url()
    if not store.valid_url(url):
        raise ValueError(
            "Give a postgres:// URL or a libpq string such as service=tinderbox"
        )
    db = store.open_postgres(url, force=True)
    try:
        store.ensure_schema(db)
        remote = sum(count(db, t) for t in store.TABLES)
    finally:
        db.close()
    store.write_private(store.URL_FILE, url + "\n")
    local = local_rows()
    switch = not local or remote
    if switch:
        store.write_private(store.BACKEND_FILE, "postgres\n")
    result = dict(ok=True, saved=store.redact(url), backend=store.backend())
    if local and remote:
        result["note"] = (
            f"Postgres already had data, so the {local} local SQLite rows were not copied."
        )
    if not switch:
        result["next"] = (
            f"Local SQLite holds {local} rows and Postgres is empty. "
            "Run tb db migrate --to postgres to copy them and switch."
        )
    return result


def local_rows():
    if not store.SQLITE.exists():
        return 0
    db = store.open_sqlite()
    try:
        store.ensure_schema(db)
        return sum(count(db, t) for t in store.TABLES)
    finally:
        db.close()


def use(args):
    if args.backend == "postgres" and not store.configured_url():
        raise ValueError("Save a connection string first with tb db set postgres")
    store.write_private(store.BACKEND_FILE, args.backend + "\n")
    return dict(ok=True, backend=store.backend())


def open_kind(kind):
    if kind == "sqlite":
        db = store.open_sqlite()
    else:
        url = store.configured_url() or store.target()
        if not url:
            raise ValueError("Save a connection string first with tb db set postgres")
        db = store.open_postgres(url, force=True)
    store.ensure_schema(db)
    return db


def snapshot(db):
    rows = {t: store.normalize(store.table_rows(db, t)) for t in store.TABLES}
    return rows, {t: store.checksum(r) for t, r in rows.items()}


def migrate(args):
    source_kind = "postgres" if args.to == "sqlite" else "sqlite"
    if store.backend() != source_kind:
        raise ValueError(f"The current backend is already {store.backend()}")
    source = open_kind(source_kind)
    target = None
    try:
        store.flush(source)
        if store.spooled():
            raise ValueError(
                "Queued writes could not be replayed. Check tb db status first."
            )
        if source.kind == "sqlite":
            # Hold the write lock from the snapshot until the file is renamed,
            # so nothing commits to SQLite that the copy would miss.
            source.busy(10_000)
            source.conn.execute("BEGIN IMMEDIATE")
        rows, sums = snapshot(source)
        cursors = import_cursors(source)
        target = open_kind(args.to)
        existing, target_sums = snapshot(target)
        counts = {t: len(r) for t, r in rows.items()}
        target_counts = {t: len(r) for t, r in existing.items()}
        same = sums == target_sums
        empty = not any(target_counts.values())
        plan = dict(
            source=source_kind,
            target=args.to,
            rows=counts,
            target_rows=target_counts,
            schema=store.SCHEMA,
        )
        if not (empty or same):
            raise ValueError(
                f"The {args.to} store already holds different data. "
                "Move it aside before migrating."
            )
        if args.dry_run:
            return dict(plan, ok=True, dry_run=True, already_copied=same and not empty)
        if not same:
            copy(target, rows, sums)
        keep_cursors(target, cursors)
        if args.to == "postgres":
            backup = store.SQLITE.with_name(
                f"lessons-{time.strftime('%Y%m%d-%H%M%S')}.db"
            )
            store.write_private(store.BACKEND_FILE, "postgres\n")
            if source.conn.in_transaction:
                source.conn.execute("COMMIT")
            source.close()
            store.SQLITE.rename(backup)
            plan["sqlite_backup"] = str(backup).replace(str(store.Path.home()), "~")
            store.save_snapshot(target)
            late = late_rows(backup, counts)
            if late:
                plan["warning"] = (
                    f"{late} rows reached the SQLite backup while migrating, from commands "
                    "that had already opened it. They were not copied."
                )
        else:
            store.write_private(store.BACKEND_FILE, "sqlite\n")
        return dict(plan, ok=True, checksums=sums)
    finally:
        source.close()
        if target:
            target.close()


def import_cursors(db):
    """Where each import left off, so the new store doesn't import it all again."""
    try:
        return db.rows("SELECT source,last_rowid,updated FROM import_state")
    except Exception:
        return []


def keep_cursors(db, cursors):
    for row in cursors:
        db.run(
            """INSERT INTO import_state(source,last_rowid,updated) VALUES (?,?,?)
               ON CONFLICT(source) DO UPDATE SET last_rowid=excluded.last_rowid,
               updated=excluded.updated
               WHERE import_state.last_rowid < excluded.last_rowid""",
            (row["source"], row["last_rowid"], row["updated"]),
        )


def late_rows(path, counts):
    """Rows committed to the old file by processes that opened it before the switch."""
    time.sleep(0.3)
    try:
        db = store.open_sqlite(path)
        try:
            return sum(max(0, count(db, t) - counts[t]) for t in store.TABLES)
        finally:
            db.close()
    except Exception:
        return 0


def copy(target, rows, sums):
    with target.transaction(lock=True):
        for table in store.TABLES:
            target.insert_many(table, rows[table], ignore=False)
            if target.kind == "postgres":
                target.run(
                    f"""SELECT setval(pg_get_serial_sequence('{table}', 'id'),
                        COALESCE((SELECT max(id) FROM {table}), 0) + 1, false)"""
                )
        _, copied = snapshot(target)
        if copied != sums:
            raise ValueError("Copied rows did not match the source. Nothing was changed.")


def grant_reader(args):
    url = store.target()
    if not url:
        raise ValueError("The reader role is for Postgres. Switch with tb db use postgres")
    pg = store.psycopg()
    from psycopg import sql

    db = store.open_postgres(url, force=True)
    try:
        store.ensure_schema(db)
        role = sql.Identifier(args.role)
        with db.conn.transaction():
            db.conn.execute(sql.SQL("GRANT USAGE ON SCHEMA tinderbox TO {}").format(role))
            for view in store.VIEWS:
                db.conn.execute(
                    sql.SQL("GRANT SELECT ON {} TO {}").format(sql.Identifier(view), role)
                )
    except pg.errors.UndefinedObject:
        raise ValueError(f"Create the role {args.role} in Postgres first") from None
    finally:
        db.close()
    return dict(ok=True, role=args.role, views=list(store.VIEWS))
