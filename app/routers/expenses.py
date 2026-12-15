from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse

from app.deps import get_current_user, get_db, templates
from app.models import User
from app.money import parse_euros_to_cents
from app.services.expense_service import (
    add_expense,
    compute_balances,
    delete_expense,
    settle,
)

router = APIRouter()


def _render_expenses_page(request, current_user, db, *, error=None, status_code=200):
    balances = compute_balances(db, current_user.group_id)
    rows = db.execute(
        "SELECT id, payer_user_id, amount_cents, description, created_at "
        "FROM expenses WHERE group_id = ? ORDER BY created_at DESC",
        (current_user.group_id,),
    ).fetchall()
    # Every user who's ever belonged to this group, active or not: past
    # expenses/balances may reference a since-removed member, and that
    # history should still show their name instead of a bare numeric id.
    all_members_ever = db.execute(
        "SELECT id, username FROM users WHERE group_id = ? ORDER BY username",
        (current_user.group_id,),
    ).fetchall()
    usernames = {row["id"]: row["username"] for row in all_members_ever}
    # Only active members are selectable for a *new* expense/settlement.
    active_members = db.execute(
        "SELECT id, username FROM users WHERE group_id = ? AND is_active = 1 "
        "ORDER BY username",
        (current_user.group_id,),
    ).fetchall()
    return templates.TemplateResponse(
        request,
        "expenses.html",
        {
            "balances": [
                {"from_user_id": from_id, "to_user_id": to_id, "amount_cents": amount}
                for (from_id, to_id), amount in balances.items()
            ],
            "expenses": [dict(row) for row in rows],
            "members": [dict(row) for row in active_members],
            "usernames": usernames,
            "current_user": current_user,
            "error": error,
        },
        status_code=status_code,
    )


@router.get("/expenses")
def view_expenses(
    request: Request,
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    return _render_expenses_page(request, current_user, db)


@router.post("/expenses")
def create_expense(
    request: Request,
    amount: str = Form(...),
    description: str = Form(...),
    participant_user_ids: list[int] = Form(...),
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    try:
        amount_cents = parse_euros_to_cents(amount)
        add_expense(
            db,
            current_user.group_id,
            current_user.id,
            amount_cents,
            description,
            participant_user_ids,
        )
    except ValueError as exc:
        return _render_expenses_page(request, current_user, db, error=str(exc), status_code=400)
    return RedirectResponse(url="/expenses", status_code=303)


@router.post("/expenses/{expense_id}/delete")
def remove_expense(
    expense_id: int,
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    try:
        delete_expense(db, current_user.group_id, expense_id)
    except LookupError as exc:
        raise HTTPException(status_code=404) from exc
    return RedirectResponse(url="/expenses", status_code=303)


@router.post("/expenses/settle")
def settle_up(
    request: Request,
    from_user_id: int = Form(...),
    to_user_id: int = Form(...),
    amount: str = Form(...),
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    # Either party to a debt may record it as settled (e.g. the creditor
    # confirming they were paid, not just the debtor paying) — so
    # from_user_id/to_user_id come from the form rather than being
    # hardcoded to current_user.id. Both are validated as members of the
    # caller's group by settle() itself; they aren't otherwise
    # security-sensitive (nothing here is gated on "must be me").
    try:
        amount_cents = parse_euros_to_cents(amount)
        settle(db, current_user.group_id, from_user_id, to_user_id, amount_cents)
    except ValueError as exc:
        return _render_expenses_page(request, current_user, db, error=str(exc), status_code=400)
    return RedirectResponse(url="/expenses", status_code=303)
