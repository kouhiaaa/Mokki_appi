import threading

import pytest

from app.db import get_connection
from app.security import hash_token
from app.services.auth_service import authenticate
from app.services.group_service import (
    InvalidTokenError,
    create_group,
    create_invite_token,
    create_reset_token,
    deactivate_member,
    redeem_invite_token,
    redeem_reset_token,
)


def test_create_group_makes_admin_user(db):
    group_id, admin_id = create_group(db, "Mäkelän mökki", "liisa", "pw123456")
    admin = db.execute("SELECT * FROM users WHERE id=?", (admin_id,)).fetchone()
    assert admin["group_id"] == group_id
    assert admin["is_admin"] == 1


def test_invite_token_redemption_creates_user_in_same_group(db):
    group_id, admin_id = create_group(db, "Mäkelän mökki", "liisa", "pw123456")
    token = create_invite_token(db, group_id, admin_id)
    new_user_id = redeem_invite_token(db, token, "pekka", "pw678901")
    user = db.execute("SELECT * FROM users WHERE id=?", (new_user_id,)).fetchone()
    assert user["group_id"] == group_id
    assert user["is_admin"] == 0


def test_invite_token_cannot_be_redeemed_twice(db):
    group_id, admin_id = create_group(db, "Mäkelän mökki", "liisa", "pw123456")
    token = create_invite_token(db, group_id, admin_id)
    redeem_invite_token(db, token, "pekka", "pw678901")
    with pytest.raises(InvalidTokenError):
        redeem_invite_token(db, token, "maija", "pw111113")


def test_expired_invite_token_is_rejected(db):
    group_id, admin_id = create_group(db, "Mäkelän mökki", "liisa", "pw123456")
    token = create_invite_token(db, group_id, admin_id)
    db.execute("UPDATE auth_tokens SET expires_at = '2000-01-01T00:00:00' WHERE token_hash = ?",
               (hash_token(token),))
    with pytest.raises(InvalidTokenError):
        redeem_invite_token(db, token, "pekka", "pw678901")


def test_unknown_token_is_rejected(db):
    with pytest.raises(InvalidTokenError):
        redeem_invite_token(db, "not-a-real-token", "pekka", "pw678901")


def test_concurrent_redemption_only_succeeds_once(db, tmp_path):
    """Two callers racing to redeem the same still-valid token must not both
    succeed. This exercises the guarded UPDATE in redeem_invite_token (not
    just the earlier read-your-own-snapshot check): each racer uses its own
    sqlite connection to the same on-disk database, so SQLite's own writer
    serialization decides which UPDATE lands first, and the other must see
    rowcount == 0 and raise, never inserting a second user."""
    group_id, admin_id = create_group(db, "Mäkelän mökki", "liisa", "pw123456")
    token = create_invite_token(db, group_id, admin_id)
    db_path = str(tmp_path / "test.db")

    results = {}
    barrier = threading.Barrier(2)

    def attempt(name, username, password):
        conn = get_connection(db_path)
        try:
            barrier.wait(timeout=10)
            try:
                user_id = redeem_invite_token(conn, token, username, password)
                results[name] = ("ok", user_id)
            except InvalidTokenError as exc:
                results[name] = ("error", str(exc))
        finally:
            conn.close()

    t1 = threading.Thread(target=attempt, args=("t1", "pekka", "pw678901"))
    t2 = threading.Thread(target=attempt, args=("t2", "maija", "pw111113"))
    t1.start()
    t2.start()
    t1.join(timeout=10)
    t2.join(timeout=10)

    outcomes = sorted(results[name][0] for name in ("t1", "t2"))
    assert outcomes == ["error", "ok"]

    user_count = db.execute(
        "SELECT COUNT(*) AS c FROM users WHERE username IN ('pekka', 'maija')"
    ).fetchone()["c"]
    assert user_count == 1


def test_admin_can_create_reset_token_for_group_member(db):
    group_id, admin_id = create_group(db, "Mäkelän mökki", "liisa", "pw123456")
    token = create_invite_token(db, group_id, admin_id)
    member_id = redeem_invite_token(db, token, "pekka", "pw678901")
    admin = authenticate(db, "liisa", "pw123456")
    reset_token = create_reset_token(db, admin, member_id)
    redeem_reset_token(db, reset_token, "newpassword1")
    assert authenticate(db, "pekka", "newpassword1") is not None


def test_non_admin_cannot_create_reset_token(db):
    group_id, admin_id = create_group(db, "Mäkelän mökki", "liisa", "pw123456")
    token = create_invite_token(db, group_id, admin_id)
    member_id = redeem_invite_token(db, token, "pekka", "pw678901")
    member = authenticate(db, "pekka", "pw678901")
    with pytest.raises(PermissionError):
        create_reset_token(db, member, member_id)


def test_admin_cannot_create_reset_token_for_other_groups_user(db):
    group_a, admin_a = create_group(db, "Mökki A", "liisa", "pw123456")
    group_b, admin_b = create_group(db, "Mökki B", "ville", "pw999999")
    admin = authenticate(db, "liisa", "pw123456")
    with pytest.raises(PermissionError):
        create_reset_token(db, admin, admin_b)


def test_create_group_rejects_short_password(db):
    with pytest.raises(ValueError):
        create_group(db, "Mökki", "liisa", "short")


def test_redeem_invite_token_rejects_short_password(db):
    group_id, admin_id = create_group(db, "Mökki", "liisa", "pw123456")
    token = create_invite_token(db, group_id, admin_id)
    with pytest.raises(ValueError):
        redeem_invite_token(db, token, "pekka", "short")
    # The token must still be unredeemed (rejecting a short password
    # shouldn't burn a single-use invite link).
    redeem_invite_token(db, token, "pekka", "pw678901")


def test_deactivate_member_prevents_login(db):
    group_id, admin_id = create_group(db, "Mökki", "liisa", "pw123456")
    token = create_invite_token(db, group_id, admin_id)
    member_id = redeem_invite_token(db, token, "pekka", "pw678901")
    admin = authenticate(db, "liisa", "pw123456")

    deactivate_member(db, admin, member_id)

    assert authenticate(db, "pekka", "pw678901") is None


def test_admin_cannot_deactivate_self(db):
    group_id, admin_id = create_group(db, "Mökki", "liisa", "pw123456")
    admin = authenticate(db, "liisa", "pw123456")
    with pytest.raises(ValueError):
        deactivate_member(db, admin, admin_id)


def test_non_admin_cannot_deactivate_member(db):
    group_id, admin_id = create_group(db, "Mökki", "liisa", "pw123456")
    token = create_invite_token(db, group_id, admin_id)
    member_id = redeem_invite_token(db, token, "pekka", "pw678901")
    member = authenticate(db, "pekka", "pw678901")
    with pytest.raises(PermissionError):
        deactivate_member(db, member, admin_id)


def test_admin_cannot_deactivate_other_groups_member(db):
    group_a, admin_a = create_group(db, "Mökki A", "liisa", "pw123456")
    group_b, admin_b = create_group(db, "Mökki B", "ville", "pw999999")
    admin = authenticate(db, "liisa", "pw123456")
    with pytest.raises(PermissionError):
        deactivate_member(db, admin, admin_b)
