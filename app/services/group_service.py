import sqlite3
from datetime import datetime, timedelta, timezone

from app.security import generate_token, hash_password, hash_token

INVITE_TOKEN_TTL = timedelta(days=7)


class InvalidTokenError(Exception):
    """Raised when an auth token is missing, expired, or already used."""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def create_group(
    conn: sqlite3.Connection, name: str, admin_username: str, admin_password: str
) -> tuple[int, int]:
    now = _now_iso()
    try:
        cur = conn.execute(
            "INSERT INTO groups (name, created_at) VALUES (?, ?)", (name, now)
        )
        group_id = cur.lastrowid
        cur = conn.execute(
            "INSERT INTO users (group_id, username, password_hash, is_admin, created_at) "
            "VALUES (?, ?, ?, 1, ?)",
            (group_id, admin_username, hash_password(admin_password), now),
        )
        admin_user_id = cur.lastrowid
        conn.commit()
        return group_id, admin_user_id
    except Exception:
        conn.rollback()
        raise


def create_invite_token(
    conn: sqlite3.Connection, group_id: int, created_by_user_id: int
) -> str:
    raw_token = generate_token()
    expires_at = (datetime.now(timezone.utc) + INVITE_TOKEN_TTL).isoformat()
    try:
        conn.execute(
            "INSERT INTO auth_tokens "
            "(group_id, purpose, token_hash, target_user_id, created_by_user_id, expires_at, used_at) "
            "VALUES (?, 'invite', ?, NULL, ?, ?, NULL)",
            (group_id, hash_token(raw_token), created_by_user_id, expires_at),
        )
        conn.commit()
        return raw_token
    except Exception:
        conn.rollback()
        raise


def redeem_invite_token(
    conn: sqlite3.Connection, token: str, username: str, password: str
) -> int:
    now = _now_iso()
    token_hash = hash_token(token)
    row = conn.execute(
        "SELECT * FROM auth_tokens WHERE token_hash = ? AND purpose = 'invite'",
        (token_hash,),
    ).fetchone()
    if row is None:
        raise InvalidTokenError("Invite token not found")
    if row["used_at"] is not None:
        raise InvalidTokenError("Invite token has already been used")
    if row["expires_at"] <= now:
        raise InvalidTokenError("Invite token has expired")

    try:
        # Guarded, single-statement claim of the token: the WHERE clause is
        # re-checked against the latest committed state at execution time
        # (not against the stale snapshot read above), and SQLite serializes
        # concurrent writers on the same file. So if two callers race to
        # redeem the same token, only one UPDATE can affect a row; the loser
        # gets rowcount == 0 here and is rejected before it ever inserts a
        # user.
        cur = conn.execute(
            "UPDATE auth_tokens SET used_at = ? WHERE id = ? AND used_at IS NULL",
            (now, row["id"]),
        )
        if cur.rowcount == 0:
            raise InvalidTokenError("Invite token has already been used")

        cur = conn.execute(
            "INSERT INTO users (group_id, username, password_hash, is_admin, created_at) "
            "VALUES (?, ?, ?, 0, ?)",
            (row["group_id"], username, hash_password(password), now),
        )
        new_user_id = cur.lastrowid
        conn.commit()
        return new_user_id
    except Exception:
        conn.rollback()
        raise
