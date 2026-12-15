import pytest

from app.services.expense_service import add_expense, compute_balances, delete_expense, settle
from app.services.group_service import create_group, create_invite_token, redeem_invite_token


def test_add_expense_rejects_non_positive_amount(db):
    group_id, payer = create_group(db, "Mökki", "liisa", "pw111111")
    with pytest.raises(ValueError):
        add_expense(db, group_id, payer, 0, "Ruokaa", [payer])

def test_add_expense_rejects_negative_amount(db):
    group_id, payer = create_group(db, "Mökki", "liisa", "pw111111")
    with pytest.raises(ValueError):
        add_expense(db, group_id, payer, -500, "Ruokaa", [payer])

def test_add_expense_rejects_empty_participants(db):
    group_id, payer = create_group(db, "Mökki", "liisa", "pw111111")
    with pytest.raises(ValueError):
        add_expense(db, group_id, payer, 4000, "Ruokaa", [])

def test_delete_expense_removes_it_from_balances(db):
    group_id, liisa = create_group(db, "Mökki", "liisa", "pw111111")
    token = create_invite_token(db, group_id, liisa)
    pekka = redeem_invite_token(db, token, "pekka", "pw222222")
    expense_id = add_expense(db, group_id, liisa, 4000, "Ruokaa", [liisa, pekka])

    delete_expense(db, group_id, expense_id)

    assert compute_balances(db, group_id) == {}

def test_delete_expense_from_other_group_raises(db):
    group_a, liisa = create_group(db, "Mökki A", "liisa", "pw111111")
    group_b, _ = create_group(db, "Mökki B", "ville", "pw222222")
    expense_id = add_expense(db, group_a, liisa, 4000, "Ruokaa", [liisa])
    with pytest.raises(LookupError):
        delete_expense(db, group_b, expense_id)

def test_balances_split_evenly_among_participants(db):
    group_id, liisa = create_group(db, "Mökki", "liisa", "pw111111")
    token = create_invite_token(db, group_id, liisa)
    pekka = redeem_invite_token(db, token, "pekka", "pw222222")
    add_expense(db, group_id, liisa, 4000, "Ruokaa", [liisa, pekka])  # 40.00e, split two ways
    balances = compute_balances(db, group_id)
    assert balances[(pekka, liisa)] == 2000  # pekka owes liisa 20.00e

def test_settlement_reduces_balance(db):
    group_id, liisa = create_group(db, "Mökki", "liisa", "pw111111")
    token = create_invite_token(db, group_id, liisa)
    pekka = redeem_invite_token(db, token, "pekka", "pw222222")
    add_expense(db, group_id, liisa, 4000, "Ruokaa", [liisa, pekka])
    settle(db, group_id, pekka, liisa, 2000)
    balances = compute_balances(db, group_id)
    assert balances.get((pekka, liisa), 0) == 0

def test_balances_scoped_to_own_group(db):
    group_a, liisa = create_group(db, "Mökki A", "liisa", "pw111111")
    token = create_invite_token(db, group_a, liisa)
    pekka = redeem_invite_token(db, token, "pekka", "pw222222")
    add_expense(db, group_a, liisa, 4000, "Ruokaa", [liisa, pekka])
    group_b, ville = create_group(db, "Mökki B", "ville", "pw333333")
    assert compute_balances(db, group_b) == {}

def test_add_expense_uneven_split_remainder_goes_to_first_participant(db):
    group_id, liisa = create_group(db, "Mökki", "liisa", "pw111111")
    token = create_invite_token(db, group_id, liisa)
    pekka = redeem_invite_token(db, token, "pekka", "pw222222")
    token2 = create_invite_token(db, group_id, liisa)
    ville = redeem_invite_token(db, token2, "ville", "pw333333")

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


def test_add_expense_rejects_duplicate_participant_ids(db):
    group_id, liisa = create_group(db, "Mökki", "liisa", "pw111111")
    token = create_invite_token(db, group_id, liisa)
    pekka = redeem_invite_token(db, token, "pekka", "pw222222")
    with pytest.raises(ValueError):
        add_expense(db, group_id, liisa, 4000, "Ruokaa", [pekka, pekka])


def test_add_expense_rejects_participant_from_another_group(db):
    group_a, liisa = create_group(db, "Mökki A", "liisa", "pw111111")
    group_b, ville = create_group(db, "Mökki B", "ville", "pw222222")
    with pytest.raises(ValueError):
        add_expense(db, group_a, liisa, 4000, "Ruokaa", [liisa, ville])


def test_add_expense_rejects_nonexistent_participant_id(db):
    group_id, liisa = create_group(db, "Mökki", "liisa", "pw111111")
    with pytest.raises(ValueError):
        add_expense(db, group_id, liisa, 4000, "Ruokaa", [liisa, 999999])


def test_settle_rejects_non_positive_amount(db):
    group_id, liisa = create_group(db, "Mökki", "liisa", "pw111111")
    token = create_invite_token(db, group_id, liisa)
    pekka = redeem_invite_token(db, token, "pekka", "pw222222")
    with pytest.raises(ValueError):
        settle(db, group_id, pekka, liisa, 0)
    with pytest.raises(ValueError):
        settle(db, group_id, pekka, liisa, -100)


def test_settle_rejects_user_from_another_group(db):
    group_a, liisa = create_group(db, "Mökki A", "liisa", "pw111111")
    group_b, ville = create_group(db, "Mökki B", "ville", "pw222222")
    with pytest.raises(ValueError):
        settle(db, group_a, liisa, ville, 1000)


def test_settle_can_be_recorded_by_the_creditor_not_just_the_debtor(db):
    """The spec allows any member to mark a balance settled, e.g. the
    creditor confirming they were paid — settle() itself places no
    restriction on which party calls it, only that both are group members."""
    group_id, liisa = create_group(db, "Mökki", "liisa", "pw111111")
    token = create_invite_token(db, group_id, liisa)
    pekka = redeem_invite_token(db, token, "pekka", "pw222222")
    add_expense(db, group_id, liisa, 4000, "Ruokaa", [liisa, pekka])  # pekka owes liisa 2000
    # liisa (the creditor) records the settlement, not pekka (the debtor).
    settle(db, group_id, pekka, liisa, 2000)
    balances = compute_balances(db, group_id)
    assert balances.get((pekka, liisa), 0) == 0


def test_compute_balances_nets_opposing_pairs(db):
    """A owes B from one expense, B owes A from another: the two debts
    should net to a single directional entry rather than showing both
    (pekka, liisa) and (liisa, pekka) as separate debts."""
    group_id, liisa = create_group(db, "Mökki", "liisa", "pw111111")
    token = create_invite_token(db, group_id, liisa)
    pekka = redeem_invite_token(db, token, "pekka", "pw222222")

    # liisa pays 4000, split evenly two ways -> pekka owes liisa 2000.
    add_expense(db, group_id, liisa, 4000, "Ruokaa", [liisa, pekka])
    # pekka pays 3000, split evenly two ways -> liisa owes pekka 1500.
    add_expense(db, group_id, pekka, 3000, "Polttopuut", [liisa, pekka])

    balances = compute_balances(db, group_id)
    # Net: pekka owed liisa 2000, liisa owed pekka 1500 -> pekka owes liisa 500 net.
    assert balances == {(pekka, liisa): 500}


def test_compute_balances_drops_pair_that_nets_to_zero(db):
    group_id, liisa = create_group(db, "Mökki", "liisa", "pw111111")
    token = create_invite_token(db, group_id, liisa)
    pekka = redeem_invite_token(db, token, "pekka", "pw222222")

    add_expense(db, group_id, liisa, 4000, "Ruokaa", [liisa, pekka])  # pekka owes liisa 2000
    add_expense(db, group_id, pekka, 4000, "Polttopuut", [liisa, pekka])  # liisa owes pekka 2000

    balances = compute_balances(db, group_id)
    assert balances == {}


def test_compute_balances_reflects_reversed_direction_after_overpayment(db):
    """An overpaying (or wrong-direction) settlement must flip the ledger's
    direction, not just erase the original debt. pekka owes liisa 300;
    pekka then records a 500 settlement to liisa (overpaying by 200) —
    liisa should now owe pekka 200, not show an empty/zero balance."""
    group_id, liisa = create_group(db, "Mökki", "liisa", "pw111111")
    token = create_invite_token(db, group_id, liisa)
    pekka = redeem_invite_token(db, token, "pekka", "pw222222")

    add_expense(db, group_id, liisa, 600, "Ruokaa", [liisa, pekka])  # pekka owes liisa 300
    settle(db, group_id, pekka, liisa, 500)  # pekka overpays by 200

    balances = compute_balances(db, group_id)
    assert balances == {(liisa, pekka): 200}


def test_compute_balances_reflects_reversed_direction_after_wrong_direction_settlement(db):
    """Same reversal, but via a settlement recorded in the direction that
    nets negative rather than an overpayment amount: pekka owes liisa 300,
    then a 500 settlement is recorded from liisa to pekka (e.g. a member
    picking the wrong "velallinen"/"saaja" pairing) -- the net effect
    (300 - 500 in liisa's favor, i.e. pekka's debt plus liisa now having
    paid pekka 500) must leave liisa owed 200 by pekka... concretely:
    pekka's 300 debt is unaffected by a payment liisa made TO pekka, so
    the two combine to pekka owing liisa 300 + 500 = 800."""
    group_id, liisa = create_group(db, "Mökki", "liisa", "pw111111")
    token = create_invite_token(db, group_id, liisa)
    pekka = redeem_invite_token(db, token, "pekka", "pw222222")

    add_expense(db, group_id, liisa, 600, "Ruokaa", [liisa, pekka])  # pekka owes liisa 300
    settle(db, group_id, liisa, pekka, 500)  # liisa (not pekka) records paying pekka 500

    balances = compute_balances(db, group_id)
    assert balances == {(pekka, liisa): 800}
