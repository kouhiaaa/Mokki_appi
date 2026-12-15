import sqlite3
from datetime import date

import pytest

from app.services.calendar_service import (
    WeekAlreadyBookedError,
    book_week,
    cancel_booking,
    list_bookings,
)
from app.services.group_service import (
    create_group,
    create_invite_token,
    redeem_invite_token,
)


def test_book_week_succeeds(db):
    group_id, user_id = create_group(db, "Mökki", "liisa", "pw123456")
    booking_id = book_week(db, group_id, user_id, date(2027, 6, 7))  # a Monday
    bookings = list_bookings(db, group_id)
    assert len(bookings) == 1 and bookings[0]["id"] == booking_id
    assert bookings[0]["username"] == "liisa"

def test_double_booking_same_week_raises(db):
    group_id, user_id = create_group(db, "Mökki", "liisa", "pw123456")
    book_week(db, group_id, user_id, date(2027, 6, 7))
    with pytest.raises(WeekAlreadyBookedError):
        book_week(db, group_id, user_id, date(2027, 6, 7))

def test_unknown_group_raises_integrity_error_not_week_conflict(db):
    _, user_id = create_group(db, "Mökki", "liisa", "pw123456")
    with pytest.raises(sqlite3.IntegrityError) as exc_info:
        book_week(db, 999, user_id, date(2027, 6, 7))
    assert not isinstance(exc_info.value, WeekAlreadyBookedError)

def test_week_start_must_be_a_monday(db):
    group_id, user_id = create_group(db, "Mökki", "liisa", "pw123456")
    with pytest.raises(ValueError):
        book_week(db, group_id, user_id, date(2027, 6, 8))  # a Tuesday

def test_list_bookings_only_returns_own_group(db):
    group_a, user_a = create_group(db, "Mökki A", "liisa", "pw111111")
    group_b, user_b = create_group(db, "Mökki B", "ville", "pw222222")
    book_week(db, group_a, user_a, date(2027, 6, 7))
    book_week(db, group_b, user_b, date(2027, 6, 7))
    assert len(list_bookings(db, group_a)) == 1

def test_cancel_booking_by_other_user_raises(db):
    group_id, user_a = create_group(db, "Mökki", "liisa", "pw111111")
    token = create_invite_token(db, group_id, user_a)
    user_b = redeem_invite_token(db, token, "pekka", "pw222222")
    booking_id = book_week(db, group_id, user_a, date(2027, 6, 7))
    with pytest.raises(PermissionError):
        cancel_booking(db, group_id, user_b, booking_id)

def test_cancel_booking_from_other_group_raises_lookup_error(db):
    group_a, user_a = create_group(db, "Mökki A", "liisa", "pw111111")
    group_b, user_b = create_group(db, "Mökki B", "ville", "pw222222")
    booking_id = book_week(db, group_a, user_a, date(2027, 6, 7))
    with pytest.raises(LookupError):
        cancel_booking(db, group_b, user_b, booking_id)
