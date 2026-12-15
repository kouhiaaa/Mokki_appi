import pytest

from app.services.expense_service import add_expense, compute_balances, settle
from app.services.group_service import create_group, create_invite_token, redeem_invite_token


def test_add_expense_rejects_non_positive_amount(db):
    group_id, payer = create_group(db, "Mökki", "liisa", "pw1")
    with pytest.raises(ValueError):
        add_expense(db, group_id, payer, 0, "Ruokaa", [payer])

def test_add_expense_rejects_empty_participants(db):
    group_id, payer = create_group(db, "Mökki", "liisa", "pw1")
    with pytest.raises(ValueError):
        add_expense(db, group_id, payer, 4000, "Ruokaa", [])

def test_balances_split_evenly_among_participants(db):
    group_id, liisa = create_group(db, "Mökki", "liisa", "pw1")
    token = create_invite_token(db, group_id, liisa)
    pekka = redeem_invite_token(db, token, "pekka", "pw2")
    add_expense(db, group_id, liisa, 4000, "Ruokaa", [liisa, pekka])  # 40.00e, split two ways
    balances = compute_balances(db, group_id)
    assert balances[(pekka, liisa)] == 2000  # pekka owes liisa 20.00e

def test_settlement_reduces_balance(db):
    group_id, liisa = create_group(db, "Mökki", "liisa", "pw1")
    token = create_invite_token(db, group_id, liisa)
    pekka = redeem_invite_token(db, token, "pekka", "pw2")
    add_expense(db, group_id, liisa, 4000, "Ruokaa", [liisa, pekka])
    settle(db, group_id, pekka, liisa, 2000)
    balances = compute_balances(db, group_id)
    assert balances.get((pekka, liisa), 0) == 0

def test_balances_scoped_to_own_group(db):
    group_a, liisa = create_group(db, "Mökki A", "liisa", "pw1")
    token = create_invite_token(db, group_a, liisa)
    pekka = redeem_invite_token(db, token, "pekka", "pw2")
    add_expense(db, group_a, liisa, 4000, "Ruokaa", [liisa, pekka])
    group_b, ville = create_group(db, "Mökki B", "ville", "pw3")
    assert compute_balances(db, group_b) == {}

def test_add_expense_uneven_split_remainder_goes_to_first_participant(db):
    group_id, liisa = create_group(db, "Mökki", "liisa", "pw1")
    token = create_invite_token(db, group_id, liisa)
    pekka = redeem_invite_token(db, token, "pekka", "pw2")
    token2 = create_invite_token(db, group_id, liisa)
    ville = redeem_invite_token(db, token2, "ville", "pw3")

    # 10.01e split three ways: 1001 // 3 = 333, remainder 2 cents.
    add_expense(db, group_id, liisa, 1001, "Polttopuut", [pekka, ville, liisa])

    rows = db.execute(
        "SELECT user_id, share_cents FROM expense_participants "
        "WHERE expense_id = (SELECT id FROM expenses WHERE group_id = ?)",
        (group_id,),
    ).fetchall()
    shares = {row["user_id"]: row["share_cents"] for row in rows}

    assert sum(shares.values()) == 1001
    # First participant in the list (pekka) absorbs the 2-cent remainder.
    assert shares[pekka] == 335
    assert shares[ville] == 333
    assert shares[liisa] == 333

    balances = compute_balances(db, group_id)
    assert balances[(pekka, liisa)] == 335
    assert balances[(ville, liisa)] == 333
