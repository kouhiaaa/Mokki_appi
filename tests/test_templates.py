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
    group_id, admin_id = create_group(db, "Mökki", "liisa", "pw12345")
    book_week(db, group_id, admin_id, date(2027, 6, 7))
    _login(client, "liisa", "pw12345")

    resp = client.get("/calendar")
    _assert_rendered_html(resp)
    assert "2027-06-07" in resp.text


def test_chores_page_renders_claimant_after_claim(db, client):
    group_id, admin_id = create_group(db, "Mökki", "liisa", "pw12345")
    chore_id = db.execute(
        "SELECT id FROM chores WHERE group_id = ? LIMIT 1", (group_id,)
    ).fetchone()["id"]
    claim_chore(db, group_id, chore_id, admin_id)
    _login(client, "liisa", "pw12345")

    resp = client.get("/chores")
    _assert_rendered_html(resp)
    assert "liisa" in resp.text


def test_maintenance_page_flags_overdue_item(db, client):
    group_id, admin_id = create_group(db, "Mökki", "liisa", "pw12345")
    # interval_days=0 so next_due == last_done_at == today, which is already
    # overdue under the real route's date.today() check.
    item_id = add_maintenance_item(db, group_id, "Terassin öljyäys", 0)
    mark_done(db, group_id, item_id, admin_id)
    _login(client, "liisa", "pw12345")

    resp = client.get("/maintenance")
    _assert_rendered_html(resp)
    assert "overdue" in resp.text


def test_expenses_page_renders_computed_balance(db, client):
    group_id, liisa = create_group(db, "Mökki", "liisa", "pw12345")
    token = create_invite_token(db, group_id, liisa)
    pekka = redeem_invite_token(db, token, "pekka", "pw54321")
    add_expense(db, group_id, liisa, 4000, "Ruokaa", [liisa, pekka])  # pekka owes liisa 2000 snt
    _login(client, "liisa", "pw12345")

    resp = client.get("/expenses")
    _assert_rendered_html(resp)
    # Balance is rendered as a euro amount (20.00 e), with usernames rather
    # than raw user ids.
    assert "20.00" in resp.text
    assert "pekka" in resp.text
    assert "liisa" in resp.text
