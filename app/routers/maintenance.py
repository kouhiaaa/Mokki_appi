from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse, RedirectResponse

from app.deps import get_current_user, get_db
from app.models import User
from app.services.maintenance_service import list_maintenance_with_next_due, mark_done

router = APIRouter()


def _serialize_item(item: dict) -> dict:
    return {
        **item,
        "last_done_at": item["last_done_at"].isoformat() if item["last_done_at"] else None,
        "next_due": item["next_due"].isoformat() if item["next_due"] else None,
    }


@router.get("/maintenance")
def view_maintenance(current_user: User = Depends(get_current_user), db=Depends(get_db)):
    items = list_maintenance_with_next_due(db, current_user.group_id, date.today())
    return JSONResponse([_serialize_item(item) for item in items])


@router.post("/maintenance/{item_id}/done")
def mark_item_done(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    try:
        mark_done(db, current_user.group_id, item_id, current_user.id)
    except LookupError as exc:
        raise HTTPException(status_code=404) from exc
    return RedirectResponse(url="/maintenance", status_code=303)
