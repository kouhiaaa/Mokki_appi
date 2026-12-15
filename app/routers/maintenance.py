from datetime import date

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse

from app.deps import get_current_user, get_db, templates
from app.models import User
from app.services.maintenance_service import (
    add_maintenance_item,
    delete_maintenance_item,
    list_maintenance_with_next_due,
    mark_done,
)

router = APIRouter()


@router.get("/maintenance")
def view_maintenance(
    request: Request,
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    items = list_maintenance_with_next_due(db, current_user.group_id, date.today())
    return templates.TemplateResponse(
        request,
        "maintenance.html",
        {"items": items, "current_user": current_user},
    )


@router.post("/maintenance")
def create_maintenance_item(
    name: str = Form(...),
    interval_days: int = Form(...),
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    # Open to any logged-in group member, not admin-gated — consistent
    # with chores and bookings (admin-gating in this app is reserved for
    # invite/reset-link generation, nothing else).
    add_maintenance_item(db, current_user.group_id, name, interval_days)
    return RedirectResponse(url="/maintenance", status_code=303)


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


@router.post("/maintenance/{item_id}/delete")
def delete_item(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    # Same open-to-any-member permission as adding/marking an item done.
    try:
        delete_maintenance_item(db, current_user.group_id, item_id)
    except LookupError as exc:
        raise HTTPException(status_code=404) from exc
    return RedirectResponse(url="/maintenance", status_code=303)
