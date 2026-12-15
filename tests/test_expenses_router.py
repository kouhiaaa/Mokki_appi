from app.services.expense_service import add_expense
from app.services.group_service import create_group, create_invite_token, redeem_invite_token


def _login(client, username, password):
    resp = client.post("/login", data={"username": username, "password": password})
    assert resp.status_code in (200, 303)


def test_create_expense_rejects_duplicate_participant_ids(db, client):
    group_id, liisa = create_group(db, "Mökki", "liisa", "pw123456")
    token = create_invite_token(db, group_id, liisa)
    pekka = redeem_invite_token(db, token, "pekka", "pw543210")
    _login(client, "liisa", "pw123456")

    resp = client.post(
        "/expenses",
        data={
            "amount": "40.00",
            "description": "Ruokaa",
            "participant_user_ids": [str(pekka), str(pekka)],
        },
    )
    assert resp.status_code == 400


def test_create_expense_rejects_participant_from_another_group(db, client):
    group_a, liisa = create_group(db, "Mökki A", "liisa", "pw123456")
    group_b, ville = create_group(db, "Mökki B", "ville", "pw999999")
    _login(client, "liisa", "pw123456")

    resp = client.post(
        "/expenses",
        data={
            "amount": "40.00",
            "description": "Ruokaa",
            "participant_user_ids": [str(liisa), str(ville)],
        },
    )
    assert resp.status_code == 400


def test_settle_up_rejects_non_positive_amount(db, client):
    group_id, liisa = create_group(db, "Mökki", "liisa", "pw123456")
    token = create_invite_token(db, group_id, liisa)
    pekka = redeem_invite_token(db, token, "pekka", "pw543210")
    _login(client, "liisa", "pw123456")

    resp = client.post(
        "/expenses/settle",
        data={"from_user_id": pekka, "to_user_id": liisa, "amount": "0"},
    )
    assert resp.status_code == 400


def test_settle_up_rejects_user_from_another_group(db, client):
    group_a, liisa = create_group(db, "Mökki A", "liisa", "pw123456")
    group_b, ville = create_group(db, "Mökki B", "ville", "pw999999")
    _login(client, "liisa", "pw123456")

    resp = client.post(
        "/expenses/settle",
        data={"from_user_id": liisa, "to_user_id": ville, "amount": "10.00"},
    )
    assert resp.status_code == 400


def test_settle_up_allows_creditor_to_record_settlement(db, client):
    group_id, liisa = create_group(db, "Mökki", "liisa", "pw123456")
    token = create_invite_token(db, group_id, liisa)
    pekka = redeem_invite_token(db, token, "pekka", "pw543210")
    add_expense(db, group_id, liisa, 4000, "Ruokaa", [liisa, pekka])  # pekka owes liisa 2000
    _login(client, "liisa", "pw123456")

    # liisa (the creditor) is logged in and records that pekka (the
    # debtor) paid, rather than being forced to log in as pekka.
    resp = client.post(
        "/expenses/settle",
        data={"from_user_id": pekka, "to_user_id": liisa, "amount": "20.00"},
        follow_redirects=False,
    )
    assert resp.status_code == 303
