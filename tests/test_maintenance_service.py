from datetime import date, timedelta

import pytest

from app.services.group_service import create_group
from app.services.maintenance_service import (
    add_maintenance_item,
    list_maintenance_with_next_due,
    mark_done,
)


def test_item_with_no_history_has_no_next_due(db):
    group_id, _ = create_group(db, "Mökki", "liisa", "pw1")
    item_id = add_maintenance_item(db, group_id, "Terassin öljyäys", 730)
    items = list_maintenance_with_next_due(db, group_id, today=date(2027, 1, 1))
    assert items[0]["next_due"] is None
    assert items[0]["is_overdue"] is False

def test_next_due_computed_from_last_completion(db):
    group_id, user_id = create_group(db, "Mökki", "liisa", "pw1")
    item_id = add_maintenance_item(db, group_id, "Terassin öljyäys", 730)
    mark_done(db, group_id, item_id, user_id)
    items = list_maintenance_with_next_due(db, group_id, today=date.today())
    assert items[0]["next_due"] == items[0]["last_done_at"] + timedelta(days=730)
    # (last_done_at parsed back to a date for this comparison)

def test_overdue_item_is_flagged(db):
    group_id, user_id = create_group(db, "Mökki", "liisa", "pw1")
    item_id = add_maintenance_item(db, group_id, "Terassin öljyäys", 730)
    mark_done(db, group_id, item_id, user_id)
    far_future = date.today() + timedelta(days=800)
    items = list_maintenance_with_next_due(db, group_id, today=far_future)
    assert items[0]["is_overdue"] is True

def test_mark_done_from_other_group_raises(db):
    group_a, user_a = create_group(db, "Mökki A", "liisa", "pw1")
    group_b, user_b = create_group(db, "Mökki B", "ville", "pw2")
    item_id = add_maintenance_item(db, group_a, "Terassin öljyäys", 730)
    with pytest.raises(LookupError):
        mark_done(db, group_b, item_id, user_b)
