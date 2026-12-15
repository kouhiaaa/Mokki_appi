import pytest

from app.security import hash_token
from app.services.group_service import (
    InvalidTokenError,
    create_group,
    create_invite_token,
    redeem_invite_token,
)


def test_create_group_makes_admin_user(db):
    group_id, admin_id = create_group(db, "Mäkelän mökki", "liisa", "pw12345")
    admin = db.execute("SELECT * FROM users WHERE id=?", (admin_id,)).fetchone()
    assert admin["group_id"] == group_id
    assert admin["is_admin"] == 1


def test_invite_token_redemption_creates_user_in_same_group(db):
    group_id, admin_id = create_group(db, "Mäkelän mökki", "liisa", "pw12345")
    token = create_invite_token(db, group_id, admin_id)
    new_user_id = redeem_invite_token(db, token, "pekka", "pw67890")
    user = db.execute("SELECT * FROM users WHERE id=?", (new_user_id,)).fetchone()
    assert user["group_id"] == group_id
    assert user["is_admin"] == 0


def test_invite_token_cannot_be_redeemed_twice(db):
    group_id, admin_id = create_group(db, "Mäkelän mökki", "liisa", "pw12345")
    token = create_invite_token(db, group_id, admin_id)
    redeem_invite_token(db, token, "pekka", "pw67890")
    with pytest.raises(InvalidTokenError):
        redeem_invite_token(db, token, "maija", "pw11111")


def test_expired_invite_token_is_rejected(db):
    group_id, admin_id = create_group(db, "Mäkelän mökki", "liisa", "pw12345")
    token = create_invite_token(db, group_id, admin_id)
    db.execute("UPDATE auth_tokens SET expires_at = '2000-01-01T00:00:00' WHERE token_hash = ?",
               (hash_token(token),))
    with pytest.raises(InvalidTokenError):
        redeem_invite_token(db, token, "pekka", "pw67890")


def test_unknown_token_is_rejected(db):
    with pytest.raises(InvalidTokenError):
        redeem_invite_token(db, "not-a-real-token", "pekka", "pw67890")
