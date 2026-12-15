import sqlite3
from collections.abc import Iterator

from fastapi import Depends, HTTPException, Request

from app.db import get_connection
from app.models import User
from app.services.auth_service import load_user_from_cookie


def get_db() -> Iterator[sqlite3.Connection]:
    conn = get_connection("mokki.db")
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
