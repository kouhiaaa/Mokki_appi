import sqlite3
from datetime import datetime, timedelta, timezone

from app.models import User
from app.security import generate_token, hash_password, hash_token

INVITE_TOKEN_TTL = timedelta(days=7)
RESET_TOKEN_TTL = timedelta(hours=24)
MIN_PASSWORD_LENGTH = 8

DEFAULT_CHORE_NAMES = ["Haravointi", "Vesien tyhjennys talveksi", "Rännien puhdistus"]


class InvalidTokenError(Exception):
    """Raised when an auth token is missing, expired, or already used."""


class UsernameTakenError(Exception):
    """Raised when a username is already in use (usernames are globally
    unique, not just unique per group — see the `users.username` schema
    constraint)."""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _assert_password_long_enough(password: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters")


def create_group(
    conn: sqlite3.Connection, name: str, admin_username: str, admin_password: str
) -> tuple[int, int]:
    _assert_password_long_enough(admin_password)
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
        conn.executemany(
            "INSERT INTO chores (group_id, name) VALUES (?, ?)",
            [(group_id, name) for name in DEFAULT_CHORE_NAMES],
        )
        conn.commit()
        return group_id, admin_user_id
    except sqlite3.IntegrityError as exc:
        conn.rollback()
        # The only realistic IntegrityError here is the users.username
        # UNIQUE constraint (usernames are unique across all groups, not
        # just within one) — surface it as a clean, catchable error
        # instead of letting it propagate as an uncaught 500.
        #
        # Deliberately does NOT interpolate admin_username into the
        # message: it's attacker-controlled (POST /groups is public) and
        # the router renders this message as HTMLResponse(str(exc), ...)
        # without escaping, so echoing it back would reopen the same
        # reflected-XSS class of bug fixed in join_form/reset_form. It
        # also doesn't need to be echoed — the caller already knows which
        # username they submitted.
        raise UsernameTakenError("That username is already taken") from exc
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
    _assert_password_long_enough(password)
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
        # user. The extra "AND expires_at > ?" closes a narrow window the
        # earlier SELECT snapshot alone wouldn't: without it, a token that
        # expired in between the SELECT above and this UPDATE could still
        # be claimed.
        cur = conn.execute(
            "UPDATE auth_tokens SET used_at = ? WHERE id = ? AND used_at IS NULL AND expires_at > ?",
            (now, row["id"], now),
        )
        if cur.rowcount == 0:
            raise InvalidTokenError("Invite token has already been used or has expired")

        cur = conn.execute(
            "INSERT INTO users (group_id, username, password_hash, is_admin, created_at) "
            "VALUES (?, ?, ?, 0, ?)",
            (row["group_id"], username, hash_password(password), now),
        )
        new_user_id = cur.lastrowid
        conn.commit()
        return new_user_id
    except sqlite3.IntegrityError as exc:
        conn.rollback()
        # Same reasoning as create_group above: username is
        # attacker-controlled and the router reflects str(exc) as raw
        # HTML, so the message must not interpolate it.
        raise UsernameTakenError("That username is already taken") from exc
    except Exception:
        conn.rollback()
        raise


def deactivate_member(
    conn: sqlite3.Connection, requesting_admin: User, target_user_id: int
) -> None:
    """Soft-delete a member: flips users.is_active off instead of deleting
    the row outright, so their past bookings/expenses/chore history (which
    other rows reference by user id) stay intact and attributable. A
    deactivated user can no longer log in (see authenticate /
    load_user_from_cookie) and drops out of member pickers for new
    expenses/settlements."""
    target_row = conn.execute(
        "SELECT group_id FROM users WHERE id = ?", (target_user_id,)
    ).fetchone()
    target_group_id = target_row["group_id"] if target_row is not None else None
    # Same enumeration-avoidance reasoning as create_reset_token: "no such
    # user" and "wrong group" collapse into one PermissionError.
    if not requesting_admin.is_admin or requesting_admin.group_id != target_group_id:
        raise PermissionError("Only an admin of the target user's group may remove them")
    if target_user_id == requesting_admin.id:
        raise ValueError("An admin cannot remove themselves")

    try:
        conn.execute("UPDATE users SET is_active = 0 WHERE id = ?", (target_user_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def create_reset_token(
    conn: sqlite3.Connection, requesting_admin: User, target_user_id: int
) -> str:
    target_row = conn.execute(
        "SELECT group_id FROM users WHERE id = ?", (target_user_id,)
    ).fetchone()
    target_group_id = target_row["group_id"] if target_row is not None else None
    # Deliberately folds "target user doesn't exist" (target_row is None,
    # so target_group_id is None and can never equal a real group_id) into
    # the same PermissionError as "wrong group". This is intentional, not
    # an oversight: a distinct error for "no such user" would let an admin
    # enumerate which user ids exist by probing this endpoint.
    if not requesting_admin.is_admin or requesting_admin.group_id != target_group_id:
        raise PermissionError("Only an admin of the target user's group may reset their password")

    raw_token = generate_token()
    expires_at = (datetime.now(timezone.utc) + RESET_TOKEN_TTL).isoformat()
    try:
        conn.execute(
            "INSERT INTO auth_tokens "
            "(group_id, purpose, token_hash, target_user_id, created_by_user_id, expires_at, used_at) "
            "VALUES (?, 'reset', ?, ?, ?, ?, NULL)",
            (
                target_group_id,
                hash_token(raw_token),
                target_user_id,
                requesting_admin.id,
                expires_at,
            ),
        )
        conn.commit()
        return raw_token
    except Exception:
        conn.rollback()
        raise


def redeem_reset_token(conn: sqlite3.Connection, token: str, new_password: str) -> None:
    _assert_password_long_enough(new_password)
    now = _now_iso()
    token_hash = hash_token(token)
    row = conn.execute(
        "SELECT * FROM auth_tokens WHERE token_hash = ? AND purpose = 'reset'",
        (token_hash,),
    ).fetchone()
    if row is None:
        raise InvalidTokenError("Reset token not found")
    if row["used_at"] is not None:
        raise InvalidTokenError("Reset token has already been used")
    if row["expires_at"] <= now:
        raise InvalidTokenError("Reset token has expired")

    try:
        # Same guarded-UPDATE-before-side-effect pattern as
        # redeem_invite_token: the conditional UPDATE claims the token
        # atomically, so a losing racer sees rowcount == 0 and is rejected
        # before it ever touches the target user's password_hash. The
        # extra "AND expires_at > ?" closes the same narrow
        # expired-between-SELECT-and-UPDATE window noted there.
        cur = conn.execute(
            "UPDATE auth_tokens SET used_at = ? WHERE id = ? AND used_at IS NULL AND expires_at > ?",
            (now, row["id"], now),
        )
        if cur.rowcount == 0:
            raise InvalidTokenError("Reset token has already been used or has expired")

        conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (hash_password(new_password), row["target_user_id"]),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
