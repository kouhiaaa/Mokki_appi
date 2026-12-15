import sqlite3
from datetime import date, datetime, timezone


class WeekAlreadyBookedError(Exception):
    """Raised when the group already has a booking for the requested week."""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def book_week(
    conn: sqlite3.Connection, group_id: int, user_id: int, week_start_date: date
) -> int:
    if week_start_date.weekday() != 0:
        raise ValueError("week_start_date must be a Monday")
    try:
        cur = conn.execute(
            "INSERT INTO bookings (group_id, user_id, week_start_date, created_at) "
            "VALUES (?, ?, ?, ?)",
            (group_id, user_id, week_start_date.isoformat(), _now_iso()),
        )
        conn.commit()
        return cur.lastrowid
    except sqlite3.IntegrityError as exc:
        conn.rollback()
        if "UNIQUE constraint failed" not in str(exc):
            raise
        raise WeekAlreadyBookedError(
            f"week {week_start_date.isoformat()} is already booked"
        ) from exc
    except Exception:
        conn.rollback()
        raise


def cancel_booking(
    conn: sqlite3.Connection, group_id: int, user_id: int, booking_id: int
) -> None:
    row = conn.execute(
        "SELECT user_id FROM bookings WHERE id = ? AND group_id = ?",
        (booking_id, group_id),
    ).fetchone()
    if row is None:
        raise LookupError(f"booking {booking_id} not found in group {group_id}")
    if row["user_id"] != user_id:
        raise PermissionError("only the booking's owner can cancel it")
    conn.execute("DELETE FROM bookings WHERE id = ?", (booking_id,))
    conn.commit()


def list_bookings(conn: sqlite3.Connection, group_id: int) -> list[dict]:
    rows = conn.execute(
        "SELECT bookings.id, bookings.group_id, bookings.user_id, "
        "bookings.week_start_date, bookings.created_at, users.username AS username "
        "FROM bookings JOIN users ON users.id = bookings.user_id "
        "WHERE bookings.group_id = ? ORDER BY week_start_date",
        (group_id,),
    ).fetchall()
    return [dict(row) for row in rows]
