"""Covers finding #6 from the final review: GET / used to 404 (breaking the
PWA manifest's start_url), unauthenticated GET requests to protected pages
returned a bare 401 JSON body instead of a login redirect, and a duplicate
username on group creation / invite redemption raised an uncaught
sqlite3.IntegrityError (-> 500) instead of a clean 400."""

from app.services.group_service import create_group, create_invite_token


def test_root_redirects_to_calendar(client):
    resp = client.get("/", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/calendar"


def test_root_redirects_to_login_when_unauthenticated(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert "Kirjaudu" in resp.text  # login page, in Finnish


def test_protected_get_routes_redirect_unauthenticated_browsers_to_login(client):
    for path in ("/calendar", "/chores", "/maintenance", "/expenses"):
        resp = client.get(path, follow_redirects=False)
        assert resp.status_code == 303, path
        assert resp.headers["location"] == "/login", path


def test_unauthenticated_post_to_protected_route_still_returns_401(client):
    # The login-redirect handler is scoped to GET requests only; POST
    # routes behind get_current_user keep returning a bare 401 so
    # non-browser/API-style callers (and HTMX fragment posts) get a
    # status they can branch on rather than a redirect to an HTML page.
    resp = client.post("/calendar", data={"week_start_date": "2027-06-07"})
    assert resp.status_code == 401


def test_create_group_form_renders(client):
    resp = client.get("/groups")
    assert resp.status_code == 200
    assert "/groups" in resp.text
    assert 'name="admin_username"' in resp.text


def test_login_page_links_to_create_group_form(client):
    resp = client.get("/login")
    assert resp.status_code == 200
    assert 'href="/groups"' in resp.text


def test_create_group_rejects_duplicate_username(db, client):
    create_group(db, "Mökki A", "liisa", "pw123456")
    resp = client.post(
        "/groups",
        data={"name": "Mökki B", "admin_username": "liisa", "admin_password": "pw999999"},
    )
    assert resp.status_code == 400


def test_join_rejects_username_already_taken(db, client):
    create_group(db, "Mökki A", "liisa", "pw123456")
    group_b, admin_b = create_group(db, "Mökki B", "ville", "pw999999")
    token = create_invite_token(db, group_b, admin_b)

    # "liisa" already exists (in a different group) — usernames are
    # globally unique, so joining with that username must be rejected
    # cleanly, not with an uncaught IntegrityError.
    resp = client.post(f"/join/{token}", data={"username": "liisa", "password": "pw111113"})
    assert resp.status_code == 400
