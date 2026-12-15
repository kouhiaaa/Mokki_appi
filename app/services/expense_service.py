import sqlite3
from datetime import datetime, timezone


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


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

    return {key: value for key, value in balances.items() if value > 0}


def settle(
    conn: sqlite3.Connection,
    group_id: int,
    from_user_id: int,
    to_user_id: int,
    amount_cents: int,
) -> None:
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
