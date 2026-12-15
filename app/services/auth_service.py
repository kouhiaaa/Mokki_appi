import os
import secrets
import sqlite3

from itsdangerous import BadSignature, SignatureExpired, TimestampSigner

from app.models import User
from app.security import verify_password

# A missing SESSION_SECRET gets a random key so tests and local dev work
# unattended. Production deployment must set SESSION_SECRET explicitly, or
# every restart invalidates all sessions (see README deployment notes).
SECRET_KEY = os.environ.get("SESSION_SECRET") or secrets.token_urlsafe(32)

SESSION_MAX_AGE_SECONDS = 30 * 24 * 60 * 60  # 30 days

_signer = TimestampSigner(SECRET_KEY)


def authenticate(conn: sqlite3.Connection, username: str, password: str) -> User | None:
    row = conn.execute(
        "SELECT * FROM users WHERE username = ? AND is_active = 1", (username,)
    ).fetchone()
    if row is None:
        return None
    try:
        if not verify_password(password, row["password_hash"]):
            return None
    except Exception:
        # A malformed/foreign password hash must fail closed, not crash.
        return None
    return User(
        id=row["id"],
        group_id=row["group_id"],
        username=row["username"],
        is_admin=bool(row["is_admin"]),
    )


def create_session_cookie(user_id: int) -> str:
    return _signer.sign(str(user_id)).decode()


def load_user_from_cookie_id(cookie_value: str) -> int | None:
    try:
        raw = _signer.unsign(cookie_value, max_age=SESSION_MAX_AGE_SECONDS)
    except (BadSignature, SignatureExpired):
        return None
    return int(raw)


def load_user_from_cookie(conn: sqlite3.Connection, cookie_value: str) -> User | None:
    user_id = load_user_from_cookie_id(cookie_value)
    if user_id is None:
        return None
    # Re-checked on every request (not just at login): a session cookie
    # for a member an admin just removed must stop working immediately,
    # not remain valid until it expires 30 days later.
    row = conn.execute(
        "SELECT * FROM users WHERE id = ? AND is_active = 1", (user_id,)
    ).fetchone()
    if row is None:
        return None
    return User(
        id=row["id"],
        group_id=row["group_id"],
        username=row["username"],
        is_admin=bool(row["is_admin"]),
    )
