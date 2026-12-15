from app.services.auth_service import (
    authenticate,
    create_session_cookie,
    load_user_from_cookie_id,
)
from app.services.group_service import create_group


def test_authenticate_returns_user_on_correct_password(db):
    group_id, admin_id = create_group(db, "Mäkelän mökki", "liisa", "pw123456")
    user = authenticate(db, "liisa", "pw123456")
    assert user is not None and user.id == admin_id and user.is_admin


def test_authenticate_returns_none_on_wrong_password(db):
    create_group(db, "Mäkelän mökki", "liisa", "pw123456")
    assert authenticate(db, "liisa", "wrongpassword") is None


def test_session_cookie_roundtrip():
    cookie = create_session_cookie(42)
    assert load_user_from_cookie_id(cookie) == 42  # pure-signing helper, no db


def test_tampered_cookie_is_rejected():
    cookie = create_session_cookie(42)
    # Flip the first character of the signed value (not the final base64
    # character of the signature): the last character of a base64-encoded
    # digest can have unused padding bits, so some substitutions there
    # decode to the same bytes and leave the signature valid by accident,
    # making that position a flaky choice for "corrupt the cookie".
    tampered = ("a" if cookie[0] != "a" else "b") + cookie[1:]
    assert load_user_from_cookie_id(tampered) is None


def test_authenticate_returns_none_on_malformed_password_hash(db):
    group_id, admin_id = create_group(db, "Mäkelän mökki", "liisa", "pw123456")
    # verify_password can raise (e.g. ValueError) on a malformed/foreign
    # hash rather than returning False; authenticate must treat that as
    # "authentication failed" instead of letting the exception propagate.
    db.execute(
        "UPDATE users SET password_hash = 'not-a-bcrypt-hash' WHERE id = ?",
        (admin_id,),
    )
    db.commit()
    assert authenticate(db, "liisa", "pw123456") is None
