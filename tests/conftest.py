from dataclasses import dataclass
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.db import get_connection, init_db
from app.deps import get_db
from app.main import app
from app.rate_limit import limiter
from app.services.calendar_service import book_week
from app.services.group_service import create_group, create_invite_token, redeem_invite_token


@pytest.fixture
def db(tmp_path):
    conn = get_connection(str(tmp_path / "test.db"))
    init_db(conn)
    yield conn
    conn.close()


@pytest.fixture
def client(db):
    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    # The session cookie is secure=True, so it only round-trips through
    # TestClient's cookie jar over an https:// base_url.
    with TestClient(app, base_url="https://testserver") as test_client:
        yield test_client
    app.dependency_overrides.pop(get_db, None)
    # slowapi's Limiter is a process-wide singleton (app/rate_limit.py), so
    # its in-memory rate-limit counters would otherwise leak across tests
    # that hit a rate-limited route (POST /login, /join/{token}, /reset/{token}).
    limiter.reset()


@dataclass
class TwoGroups:
    booking_id: int


@pytest.fixture
def two_groups(client, db):
    """Creates two groups, books a week in group B, and logs the test
    client in as group A's admin. Returns the group B booking id so tests
    can try to act on it while authenticated as group A."""
    group_a, _admin_a = create_group(db, "Mokki A", "liisa", "pw123456")
    group_b, admin_b = create_group(db, "Mokki B", "ville", "pw999999")
    booking_id = book_week(db, group_b, admin_b, date(2027, 6, 7))

    resp = client.post("/login", data={"username": "liisa", "password": "pw123456"})
    assert resp.status_code in (200, 303)

    return TwoGroups(booking_id=booking_id)


@pytest.fixture
def member_session(client, db):
    """Creates a group with an admin and a non-admin member, and logs the
    test client in as the non-admin member."""
    group_id, admin_id = create_group(db, "Mokki M", "admin1", "pw123456")
    token = create_invite_token(db, group_id, admin_id)
    redeem_invite_token(db, token, "member1", "pw543210")

    resp = client.post("/login", data={"username": "member1", "password": "pw543210"})
    assert resp.status_code in (200, 303)

    return client
