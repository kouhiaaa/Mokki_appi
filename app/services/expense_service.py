import sqlite3
from datetime import datetime, timezone


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _assert_all_members_of_group(
    conn: sqlite3.Connection, group_id: int, user_ids: list[int]
) -> None:
    """Raise ValueError unless every id in user_ids is a member of
    group_id. Prevents a client from passing in a user id from another
    group (which would silently distort that group's ledger) or a
    nonexistent id (which would otherwise trip a foreign-key constraint
    uncaught, producing an uncontrolled 500 and an ID-enumeration oracle
    via the success/500 distinction)."""
    unique_ids = set(user_ids)
    placeholders = ",".join("?" for _ in unique_ids)
    row = conn.execute(
        f"SELECT COUNT(*) AS c FROM users WHERE group_id = ? AND is_active = 1 "
        f"AND id IN ({placeholders})",
        (group_id, *unique_ids),
    ).fetchone()
    if row["c"] != len(unique_ids):
        raise ValueError("All user ids must belong to the caller's group")


def add_expense(
    conn: sqlite3.Connection,
    group_id: int,
    payer_user_id: int,
    amount_cents: int,
    description: str,
    participant_user_ids: list[int],
) -> int:
    if amount_cents <= 0:
        raise ValueError("amount_cents must be positive")
    if not participant_user_ids:
        raise ValueError("participant_user_ids must not be empty")
    if len(set(participant_user_ids)) != len(participant_user_ids):
        raise ValueError("participant_user_ids must not contain duplicates")
    _assert_all_members_of_group(conn, group_id, participant_user_ids)

    share_cents = amount_cents // len(participant_user_ids)
    remainder = amount_cents - share_cents * len(participant_user_ids)

    try:
        cur = conn.execute(
            "INSERT INTO expenses (group_id, payer_user_id, amount_cents, description, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (group_id, payer_user_id, amount_cents, description, _now_iso()),
        )
        expense_id = cur.lastrowid
        conn.executemany(
            "INSERT INTO expense_participants (expense_id, user_id, share_cents) VALUES (?, ?, ?)",
            [
                (
                    expense_id,
                    user_id,
                    share_cents + remainder if i == 0 else share_cents,
                )
                for i, user_id in enumerate(participant_user_ids)
            ],
        )
        conn.commit()
        return expense_id
    except Exception:
        conn.rollback()
        raise


def delete_expense(conn: sqlite3.Connection, group_id: int, expense_id: int) -> None:
    """Delete an expense (and its participant shares) entirely. Any group
    member may delete any expense in their own group — matching this app's
    existing trust model, where either party to a debt can already record
    a settlement on the other's behalf (see settle_up in routers/expenses.py).
    This exists so a mistyped amount or wrong participant list can be fixed
    by just re-entering it, rather than living in the ledger forever."""
    row = conn.execute(
        "SELECT id FROM expenses WHERE id = ? AND group_id = ?", (expense_id, group_id)
    ).fetchone()
    if row is None:
        raise LookupError(f"expense {expense_id} not found in group {group_id}")

    try:
        conn.execute("DELETE FROM expense_participants WHERE expense_id = ?", (expense_id,))
        conn.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def compute_balances(
    conn: sqlite3.Connection, group_id: int
) -> dict[tuple[int, int], int]:
    balances: dict[tuple[int, int], int] = {}

    expense_rows = conn.execute(
        """
        SELECT expenses.payer_user_id AS payer_user_id,
               expense_participants.user_id AS participant_user_id,
               expense_participants.share_cents AS share_cents
        FROM expenses
        JOIN expense_participants ON expense_participants.expense_id = expenses.id
        WHERE expenses.group_id = ?
        """,
        (group_id,),
    ).fetchall()
    for row in expense_rows:
        if row["participant_user_id"] == row["payer_user_id"]:
            continue
        key = (row["participant_user_id"], row["payer_user_id"])
        balances[key] = balances.get(key, 0) + row["share_cents"]

    settlement_rows = conn.execute(
        "SELECT from_user_id, to_user_id, amount_cents FROM settlements WHERE group_id = ?",
        (group_id,),
    ).fetchall()
    for row in settlement_rows:
        key = (row["from_user_id"], row["to_user_id"])
        balances[key] = balances.get(key, 0) - row["amount_cents"]

    # Net opposing-direction pairs on the raw signed balances — BEFORE any
    # positive-only filtering. A settlement can be recorded in either
    # direction and can overpay (e.g. A owes B 300, then a 500 settlement
    # from A to B is recorded): that makes balances[(A, B)] negative,
    # meaning B now actually owes A 200. If we filtered out non-positive
    # entries first (as an earlier version of this function did), that
    # negative entry would simply disappear before netting ever saw it,
    # silently losing the reversed debt instead of surfacing it. Netting
    # on the unfiltered dict and only dropping non-positive results at
    # the very end keeps that information.
    netted: dict[tuple[int, int], int] = {}
    seen_pairs: set[frozenset[int]] = set()
    for (x, y) in balances:
        pair = frozenset((x, y))
        if pair in seen_pairs:
            continue
        seen_pairs.add(pair)
        net = balances.get((x, y), 0) - balances.get((y, x), 0)
        if net > 0:
            netted[(x, y)] = net
        elif net < 0:
            netted[(y, x)] = -net
        # net == 0: the pair is fully settled against each other, drop it.

    return netted


def settle(
    conn: sqlite3.Connection,
    group_id: int,
    from_user_id: int,
    to_user_id: int,
    amount_cents: int,
) -> None:
    if amount_cents <= 0:
        raise ValueError("amount_cents must be positive")
    _assert_all_members_of_group(conn, group_id, [from_user_id, to_user_id])

    try:
        conn.execute(
            "INSERT INTO settlements (group_id, from_user_id, to_user_id, amount_cents, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (group_id, from_user_id, to_user_id, amount_cents, _now_iso()),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
