def test_booking_route_rejects_other_groups_booking_id(client, two_groups):
    # two_groups fixture logs in as group A's admin, returns (client, group_b_booking_id)
    resp = client.post(f"/calendar/{two_groups.booking_id}/cancel")
    assert resp.status_code == 404


def test_invite_route_requires_admin(client, member_session):
    resp = client.post("/groups/invite")
    assert resp.status_code == 403


def test_admin_panel_get_requires_admin(client, member_session):
    resp = client.get("/admin")
    assert resp.status_code == 403


def test_admin_invite_route_requires_admin(client, member_session):
    resp = client.post("/admin/invite")
    assert resp.status_code == 403


def test_admin_reset_link_route_requires_admin(client, member_session):
    resp = client.post("/admin/reset-link", data={"target_user_id": 1})
    assert resp.status_code == 403


def test_admin_remove_member_route_requires_admin(client, member_session):
    resp = client.post("/admin/members/1/remove")
    assert resp.status_code == 403


def test_login_rate_limited_after_repeated_failures(client):
    for _ in range(10):
        client.post("/login", data={"username": "liisa", "password": "wrong"})
    resp = client.post("/login", data={"username": "liisa", "password": "wrong"})
    assert resp.status_code == 429
