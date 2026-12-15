import sqlite3
from datetime import datetime, timezone


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def list_chores_with_history(conn: sqlite3.Connection, group_id: int) -> list[dict]:
    rows = conn.execute(
        """
        SELECT
            chores.id AS id,
            chores.name AS name,
            last_completion.completed_at AS last_completed_at,
            users.username AS last_completed_by
        FROM chores
        LEFT JOIN (
            SELECT chore_id, MAX(completed_at) AS completed_at
            FROM chore_completions
            GROUP BY chore_id
        ) AS last_completion ON last_completion.chore_id = chores.id
        LEFT JOIN chore_completions
            ON chore_completions.chore_id = last_completion.chore_id
            AND chore_completions.completed_at = last_completion.completed_at
        LEFT JOIN users ON users.id = chore_completions.user_id
        WHERE chores.group_id = ?
        GROUP BY chores.id
        ORDER BY chores.name
        """,
        (group_id,),
    ).fetchall()
    return [dict(row) for row in rows]


def claim_chore(
    conn: sqlite3.Connection, group_id: int, chore_id: int, user_id: int
) -> None:
    row = conn.execute(
        "SELECT id FROM chores WHERE id = ? AND group_id = ?",
        (chore_id, group_id),
    ).fetchone()
    if row is None:
        raise LookupError(f"chore {chore_id} not found in group {group_id}")

    try:
        conn.execute(
            "INSERT INTO chore_completions (chore_id, user_id, completed_at) VALUES (?, ?, ?)",
            (chore_id, user_id, _now_iso()),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
