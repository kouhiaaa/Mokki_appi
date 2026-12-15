import os
import sqlite3
from collections.abc import Iterator

from fastapi import Depends, HTTPException, Request
from fastapi.templating import Jinja2Templates

from app.db import get_connection
from app.models import User
from app.money import format_cents_as_euros
from app.services.auth_service import load_user_from_cookie

# Shared Jinja2 environment used by every router to render HTML. Defined
# here (rather than in app/main.py) so routers can import it without a
# circular import, since app/main.py imports the routers themselves.
templates = Jinja2Templates(directory="app/templates")
templates.env.filters["euros"] = format_cents_as_euros


def db_path() -> str:
    """Path to the SQLite database file. Overridable via MOKKI_DB_PATH so
    a deployer can point it at a persistent volume (see README) without
    having to change the process's working directory — which would also
    break the app's other relative paths (app/static, app/templates)."""
    return os.environ.get("MOKKI_DB_PATH", "mokki.db")


def get_db() -> Iterator[sqlite3.Connection]:
    conn = get_connection(db_path())
    try:
        yield conn
    finally:
        conn.close()


def get_current_user(request: Request, db: sqlite3.Connection = Depends(get_db)) -> User:
    cookie_value = request.cookies.get("session")
    user = load_user_from_cookie(db, cookie_value) if cookie_value else None
    if user is None:
        raise HTTPException(status_code=401)
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if not user.is_admin:
        raise HTTPException(status_code=403)
    return user
