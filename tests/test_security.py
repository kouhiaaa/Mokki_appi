from app.security import generate_token, hash_password, hash_token, verify_password


def test_hash_and_verify_roundtrip():
    h = hash_password("correct horse battery staple")
    assert verify_password("correct horse battery staple", h)
    assert not verify_password("wrong", h)

def test_hash_password_never_returns_plaintext():
    assert hash_password("secret") != "secret"

def test_generate_token_is_unique_and_urlsafe():
    a, b = generate_token(), generate_token()
    assert a != b
    assert all(c.isalnum() or c in "-_" for c in a)

def test_hash_token_is_deterministic_and_one_way():
    t = generate_token()
    assert hash_token(t) == hash_token(t)
    assert hash_token(t) != t
