import pytest

from app.services.chore_service import claim_chore, list_chores_with_history
from app.services.group_service import create_group


def test_new_group_has_three_seeded_chores(db):
    group_id, _ = create_group(db, "Mökki", "liisa", "pw111111")
    chores = list_chores_with_history(db, group_id)
    assert {c["name"] for c in chores} == {
        "Haravointi", "Vesien tyhjennys talveksi", "Rännien puhdistus"}
    assert all(c["last_completed_at"] is None for c in chores)

def test_claim_chore_records_history(db):
    group_id, user_id = create_group(db, "Mökki", "liisa", "pw111111")
    chore_id = list_chores_with_history(db, group_id)[0]["id"]
    claim_chore(db, group_id, chore_id, user_id)
    chores = list_chores_with_history(db, group_id)
    claimed = next(c for c in chores if c["id"] == chore_id)
    assert claimed["last_completed_by"] == "liisa"

def test_claim_chore_from_other_group_raises(db):
    group_a, user_a = create_group(db, "Mökki A", "liisa", "pw111111")
    group_b, user_b = create_group(db, "Mökki B", "ville", "pw222222")
    chore_id = list_chores_with_history(db, group_a)[0]["id"]
    with pytest.raises(LookupError):
        claim_chore(db, group_b, chore_id, user_b)
