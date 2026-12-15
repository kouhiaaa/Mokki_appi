import sqlite3
from datetime import datetime, timezone

DDL = """
CREATE TABLE IF NOT EXISTS groups (id INTEGER PRIMARY KEY, name TEXT NOT NULL, created_at TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY, group_id INTEGER NOT NULL REFERENCES groups(id),
  username TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL,
  is_admin INTEGER NOT NULL DEFAULT 0, is_active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS auth_tokens (
  id INTEGER PRIMARY KEY, group_id INTEGER NOT NULL REFERENCES groups(id),
  purpose TEXT NOT NULL CHECK (purpose IN ('invite','reset')),
  token_hash TEXT NOT NULL UNIQUE, target_user_id INTEGER REFERENCES users(id),
  created_by_user_id INTEGER NOT NULL REFERENCES users(id),
  expires_at TEXT NOT NULL, used_at TEXT
);

CREATE TABLE IF NOT EXISTS bookings (
  id INTEGER PRIMARY KEY, group_id INTEGER NOT NULL REFERENCES groups(id),
  user_id INTEGER NOT NULL REFERENCES users(id),
  week_start_date TEXT NOT NULL, created_at TEXT NOT NULL,
  UNIQUE (group_id, week_start_date)
);

CREATE TABLE IF NOT EXISTS chores (
  id INTEGER PRIMARY KEY, group_id INTEGER NOT NULL REFERENCES groups(id), name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chore_completions (
  id INTEGER PRIMARY KEY, chore_id INTEGER NOT NULL REFERENCES chores(id),
  user_id INTEGER NOT NULL REFERENCES users(id), completed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS maintenance_items (
  id INTEGER PRIMARY KEY, group_id INTEGER NOT NULL REFERENCES groups(id),
  name TEXT NOT NULL, interval_days INTEGER NOT NULL, created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS maintenance_completions (
  id INTEGER PRIMARY KEY, maintenance_item_id INTEGER NOT NULL REFERENCES maintenance_items(id),
  user_id INTEGER NOT NULL REFERENCES users(id), completed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS expenses (
  id INTEGER PRIMARY KEY, group_id INTEGER NOT NULL REFERENCES groups(id),
  payer_user_id INTEGER NOT NULL REFERENCES users(id), amount_cents INTEGER NOT NULL,
  description TEXT NOT NULL, created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS expense_participants (
  id INTEGER PRIMARY KEY, expense_id INTEGER NOT NULL REFERENCES expenses(id),
  user_id INTEGER NOT NULL REFERENCES users(id), share_cents INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS settlements (
  id INTEGER PRIMARY KEY, group_id INTEGER NOT NULL REFERENCES groups(id),
  from_user_id INTEGER NOT NULL REFERENCES users(id), to_user_id INTEGER NOT NULL REFERENCES users(id),
  amount_cents INTEGER NOT NULL, created_at TEXT NOT NULL
);
"""


def get_connection(path: str) -> sqlite3.Connection:
    # check_same_thread=False: FastAPI runs sync route handlers (and their
    # sync dependencies) in a worker thread pool. A single request's
    # dependency and endpoint share one thread, so production's per-request
    # get_db() is unaffected either way; but tests share one long-lived
    # connection (the `db` fixture) across many requests via a dependency
    # override, and the pool hands those requests to different threads.
    # SQLite's own serialization of writers (relied on elsewhere, e.g. the
    # guarded-UPDATE token redemption) still applies per connection
    # regardless of this flag.
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    # WAL lets readers and a writer proceed concurrently instead of the
    # default rollback journal's exclusive write lock, and busy_timeout
    # makes a writer that does collide (two family members submitting at
    # the same instant) retry for 5s instead of failing immediately with
    # "database is locked". In-memory test databases (":memory:") don't
    # support WAL and silently fall back to the default journal mode.
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


def _add_column_if_missing(conn: sqlite3.Connection, table: str, column: str, ddl: str) -> None:
    existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
    if column not in existing:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {ddl}")


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(DDL)
    # Migrations for columns added after a table already shipped:
    # CREATE TABLE IF NOT EXISTS above only covers a brand-new database
    # file, so an existing one needs these added explicitly.
    _add_column_if_missing(
        conn, "maintenance_items", "created_at", "created_at TEXT NOT NULL DEFAULT ''"
    )
    conn.execute(
        "UPDATE maintenance_items SET created_at = ? WHERE created_at = ''",
        (datetime.now(timezone.utc).isoformat(),),
    )
    _add_column_if_missing(
        conn, "users", "is_active", "is_active INTEGER NOT NULL DEFAULT 1"
    )
    conn.commit()
