import sqlite3

DDL = """
CREATE TABLE IF NOT EXISTS groups (id INTEGER PRIMARY KEY, name TEXT NOT NULL, created_at TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY, group_id INTEGER NOT NULL REFERENCES groups(id),
  username TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL,
  is_admin INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL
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
  name TEXT NOT NULL, interval_days INTEGER NOT NULL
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
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(DDL)
    conn.commit()
