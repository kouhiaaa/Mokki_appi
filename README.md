# Mökki

A small multi-tenant cabin-management web app: shared booking calendar, seasonal
chores, maintenance reminders, and expense splitting for a cabin ("mökki") group.
Built with FastAPI, SQLite, and server-rendered Jinja2/HTMX templates.

## Setup

```bash
pip install -r requirements.txt
```

## Running locally

```bash
uvicorn app.main:app --reload
```

The app serves on `http://127.0.0.1:8000/`. On first boot it creates `mokki.db`
(a SQLite file) in the working directory and initializes the schema.

## Running tests

```bash
pytest
```

## Deployment

Deploy to [Fly.io](https://fly.io) or [Render](https://render.com) — either
satisfies the project's "free/cheap tier, HTTPS by default" constraint; the
exact choice is the deployer's call.

Before the first production deploy:

- **Set the `SESSION_SECRET` environment variable** to a long random value.
  Session cookies are signed with this secret; restarting the app without a
  stable `SESSION_SECRET` invalidates every existing session, logging all
  users out.
- **Put the SQLite file on a persistent volume**, not ephemeral container
  storage. Both Fly.io and Render support attaching a persistent volume to a
  service. Without one, `mokki.db` — and every booking, chore, maintenance
  record, and expense in it — is lost on each redeploy or restart.
  Set the **`MOKKI_DB_PATH`** environment variable to the file's path on
  that volume (e.g. `/data/mokki.db`); it defaults to `mokki.db` in the
  working directory if unset. This lets the database live outside the
  working directory without affecting the app's other relative paths
  (`app/static`, `app/templates`), which stay resolved from the directory
  `uvicorn` is started in.
- **Run `uvicorn` with `--proxy-headers --forwarded-allow-ips=<proxy IP range>`**
  (or the equivalent for whichever ASGI server you actually deploy) when
  running behind a reverse proxy, which Fly.io and Render both put in front
  of your app. Without this, every request's remote address resolves to the
  proxy's own IP, and slowapi's rate limiter (keyed on `get_remote_address`)
  then treats every client as the same caller — turning the 10/minute login
  limit into a single limit shared by all users instead of a per-user one.
- **Back up the SQLite file regularly.** It's the only copy of every
  booking, chore, maintenance record, and expense — a persistent volume
  protects against a redeploy wiping it, but not against disk corruption
  or an accidental bad write. A simple cron-style copy is enough for this
  app's scale:
  ```bash
  sqlite3 /data/mokki.db ".backup /data/backups/mokki-$(date +%F).db"
  ```
  (`.backup` takes a consistent snapshot even while the app is writing to
  the database, unlike a plain file copy.) Keep a handful of recent
  backups and copy them off the same volume periodically — a backup that
  lives next to the file it backs up doesn't survive that volume being
  lost.

## Notes on SQLite under concurrent use

The app enables WAL mode and a 5-second busy timeout (`app/db.py`), so two
family members submitting at the same moment retry briefly instead of
failing outright with "database is locked". WAL mode leaves behind
`mokki.db-wal` and `mokki.db-shm` files alongside `mokki.db` — back up all
three together (or run `PRAGMA wal_checkpoint(TRUNCATE);` before a backup
that only copies the main file).
