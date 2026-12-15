import sqlite3
from datetime import date, datetime, timedelta, timezone


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def add_maintenance_item(
    conn: sqlite3.Connection, group_id: int, name: str, interval_days: int
) -> int:
    try:
        cur = conn.execute(
            "INSERT INTO maintenance_items (group_id, name, interval_days) VALUES (?, ?, ?)",
            (group_id, name, interval_days),
        )
        conn.commit()
        return cur.lastrowid
    except Exception:
        conn.rollback()
        raise


def mark_done(
    conn: sqlite3.Connection, group_id: int, item_id: int, user_id: int
) -> None:
    row = conn.execute(
        "SELECT id FROM maintenance_items WHERE id = ? AND group_id = ?",
        (item_id, group_id),
    ).fetchone()
    if row is None:
        raise LookupError(f"maintenance item {item_id} not found in group {group_id}")

    try:
        conn.execute(
            "INSERT INTO maintenance_completions (maintenance_item_id, user_id, completed_at) "
            "VALUES (?, ?, ?)",
            (item_id, user_id, _now_iso()),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def list_maintenance_with_next_due(
    conn: sqlite3.Connection, group_id: int, today: date
) -> list[dict]:
    rows = conn.execute(
        """
        SELECT
            maintenance_items.id AS id,
            maintenance_items.name AS name,
            maintenance_items.interval_days AS interval_days,
            last_completion.completed_at AS last_completed_at
        FROM maintenance_items
        LEFT JOIN (
            SELECT maintenance_item_id, MAX(completed_at) AS completed_at
            FROM maintenance_completions
            GROUP BY maintenance_item_id
        ) AS last_completion
            ON last_completion.maintenance_item_id = maintenance_items.id
        WHERE maintenance_items.group_id = ?
        ORDER BY maintenance_items.name
        """,
        (group_id,),
    ).fetchall()

    items = []
    for row in rows:
        last_done_at = (
            datetime.fromisoformat(row["last_completed_at"]).date()
            if row["last_completed_at"] is not None
            else None
        )
        next_due = (
            last_done_at + timedelta(days=row["interval_days"])
            if last_done_at is not None
            else None
        )
        items.append(
            {
                "id": row["id"],
                "name": row["name"],
                "interval_days": row["interval_days"],
                "last_done_at": last_done_at,
                "next_due": next_due,
                "is_overdue": next_due is not None and next_due <= today,
            }
        )
    return items
