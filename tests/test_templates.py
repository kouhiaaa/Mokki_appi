from datetime import date

from app.services.calendar_service import book_week
from app.services.chore_service import claim_chore
from app.services.expense_service import add_expense
from app.services.group_service import create_group, create_invite_token, redeem_invite_token
from app.services.maintenance_service import add_maintenance_item, mark_done


def _login(client, username, password):
    resp = client.post("/login", data={"username": username, "password": password})
    assert resp.status_code in (200, 303)


def _assert_rendered_html(resp):
    # Distinguishes an actual Jinja2 TemplateResponse from the old
    # JSONResponse (which would still contain the same data as a JSON
    # substring and so wouldn't be caught by a plain "data in resp.text"
    # check alone).
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]


def test_calendar_page_renders_a_real_booking(db, client):
    group_id, admin_id = create_group(db, "Mökki", "liisa", "pw123456")
    book_week(db, group_id, admin_id, date(2027, 6, 7))
    _login(client, "liisa", "pw123456")

    resp = client.get("/calendar")
    _assert_rendered_html(resp)
    assert "2027-06-07" in resp.text
    assert "liisa" in resp.text


def test_chores_page_renders_claimant_after_claim(db, client):
    group_id, admin_id = create_group(db, "Mökki", "liisa", "pw123456")
    chore_id = db.execute(
        "SELECT id FROM chores WHERE group_id = ? LIMIT 1", (group_id,)
    ).fetchone()["id"]
    claim_chore(db, group_id, chore_id, admin_id)
    _login(client, "liisa", "pw123456")

    resp = client.get("/chores")
    _assert_rendered_html(resp)
    assert "liisa" in resp.text


def test_maintenance_page_flags_overdue_item(db, client):
    group_id, admin_id = create_group(db, "Mökki", "liisa", "pw123456")
    # interval_days=0 so next_due == last_done_at == today, which is already
    # overdue under the real route's date.today() check.
    item_id = add_maintenance_item(db, group_id, "Terassin öljyäys", 0)
    mark_done(db, group_id, item_id, admin_id)
    _login(client, "liisa", "pw123456")

    resp = client.get("/maintenance")
    _assert_rendered_html(resp)
    assert "overdue" in resp.text


def test_maintenance_create_route_adds_item_visible_on_list(db, client):
    group_id, admin_id = create_group(db, "Mökki", "liisa", "pw123456")
    _login(client, "liisa", "pw123456")

    resp = client.post(
        "/maintenance",
        data={"name": "Takan nuohous", "interval_days": 365},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    assert resp.headers["location"] == "/maintenance"

    resp = client.get("/maintenance")
    _assert_rendered_html(resp)
    assert "Takan nuohous" in resp.text


def test_admin_panel_shows_members_and_generated_invite_url(db, client):
    group_id, admin_id = create_group(db, "Mökki", "liisa", "pw123456")
    token = create_invite_token(db, group_id, admin_id)
    redeem_invite_token(db, token, "pekka", "pw543210")
    _login(client, "liisa", "pw123456")

    resp = client.get("/admin")
    _assert_rendered_html(resp)
    assert "liisa" in resp.text
    assert "pekka" in resp.text

    resp = client.post("/admin/invite")
    _assert_rendered_html(resp)
    assert "/join/" in resp.text


def test_admin_panel_generates_reset_link_for_group_member(db, client):
    group_id, admin_id = create_group(db, "Mökki", "liisa", "pw123456")
    token = create_invite_token(db, group_id, admin_id)
    pekka = redeem_invite_token(db, token, "pekka", "pw543210")
    _login(client, "liisa", "pw123456")

    resp = client.post("/admin/reset-link", data={"target_user_id": pekka})
    _assert_rendered_html(resp)
    assert "/reset/" in resp.text


def test_admin_panel_removes_member_and_blocks_their_login(db, client):
    group_id, admin_id = create_group(db, "Mökki", "liisa", "pw123456")
    token = create_invite_token(db, group_id, admin_id)
    pekka = redeem_invite_token(db, token, "pekka", "pw678901")
    _login(client, "liisa", "pw123456")

    resp = client.post(f"/admin/members/{pekka}/remove")
    _assert_rendered_html(resp)
    assert "pekka" not in resp.text

    resp = client.post("/login", data={"username": "pekka", "password": "pw678901"})
    assert resp.status_code == 401


def test_admin_panel_reset_link_rejects_other_groups_user(db, client):
    group_a, admin_a = create_group(db, "Mökki A", "liisa", "pw123456")
    group_b, admin_b = create_group(db, "Mökki B", "ville", "pw999999")
    _login(client, "liisa", "pw123456")

    resp = client.post("/admin/reset-link", data={"target_user_id": admin_b})
    assert resp.status_code == 403


def test_expenses_page_renders_computed_balance(db, client):
    group_id, liisa = create_group(db, "Mökki", "liisa", "pw123456")
    token = create_invite_token(db, group_id, liisa)
    pekka = redeem_invite_token(db, token, "pekka", "pw543210")
    add_expense(db, group_id, liisa, 4000, "Ruokaa", [liisa, pekka])  # pekka owes liisa 2000 snt
    _login(client, "liisa", "pw123456")

    resp = client.get("/expenses")
    _assert_rendered_html(resp)
    # Balance is rendered as a euro amount (20.00 e), with usernames rather
    # than raw user ids.
    assert "20.00" in resp.text


def test_create_expense_route_accepts_euros_and_deletes_it(db, client):
    group_id, liisa = create_group(db, "Mökki", "liisa", "pw123456")
    token = create_invite_token(db, group_id, liisa)
    pekka = redeem_invite_token(db, token, "pekka", "pw543210")
    _login(client, "liisa", "pw123456")

    resp = client.post(
        "/expenses",
        data={
            "amount": "12.50",
            "description": "Leipää",
            "participant_user_ids": [str(liisa), str(pekka)],
        },
        follow_redirects=False,
    )
    assert resp.status_code == 303

    resp = client.get("/expenses")
    assert "Leipää" in resp.text
    assert "12.50" in resp.text

    expense_id = db.execute(
        "SELECT id FROM expenses WHERE description = 'Leipää'"
    ).fetchone()["id"]
    resp = client.post(f"/expenses/{expense_id}/delete", follow_redirects=False)
    assert resp.status_code == 303

    resp = client.get("/expenses")
    assert "Leipää" not in resp.text
    assert "pekka" in resp.text
    assert "liisa" in resp.text
