from datetime import date

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse

from app.deps import get_current_user, get_db, templates
from app.models import User
from app.services.calendar_service import (
    WeekAlreadyBookedError,
    book_week,
    cancel_booking,
    list_bookings,
)

router = APIRouter()


def _render_calendar_page(request, current_user, db, *, error=None, status_code=200):
    bookings = list_bookings(db, current_user.group_id)
    return templates.TemplateResponse(
        request,
        "calendar.html",
        {"bookings": bookings, "current_user": current_user, "error": error},
        status_code=status_code,
    )


@router.get("/calendar")
def view_calendar(
    request: Request,
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    return _render_calendar_page(request, current_user, db)


@router.post("/calendar")
def create_booking(
    request: Request,
    week_start_date: date = Form(...),
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    try:
        book_week(db, current_user.group_id, current_user.id, week_start_date)
    except WeekAlreadyBookedError:
        return _render_calendar_page(
            request, current_user, db, error="Tämä viikko on jo varattu.", status_code=409
        )
    except ValueError as exc:
        return _render_calendar_page(request, current_user, db, error=str(exc), status_code=400)
    return RedirectResponse(url="/calendar", status_code=303)


@router.post("/calendar/{booking_id}/cancel")
def cancel(
    booking_id: int,
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    try:
        cancel_booking(db, current_user.group_id, current_user.id, booking_id)
    except LookupError as exc:
        raise HTTPException(status_code=404) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403) from exc
    return RedirectResponse(url="/calendar", status_code=303)
