from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import JSONResponse, RedirectResponse

from app.deps import get_current_user, get_db, templates
from app.models import User
from app.services.expense_service import add_expense, compute_balances, settle

router = APIRouter()


@router.get("/expenses")
def view_expenses(
    request: Request,
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    balances = compute_balances(db, current_user.group_id)
    rows = db.execute(
        "SELECT id, payer_user_id, amount_cents, description, created_at "
        "FROM expenses WHERE group_id = ? ORDER BY created_at DESC",
        (current_user.group_id,),
    ).fetchall()
    members = db.execute(
        "SELECT id, username FROM users WHERE group_id = ? ORDER BY username",
        (current_user.group_id,),
    ).fetchall()
    usernames = {row["id"]: row["username"] for row in members}
    return templates.TemplateResponse(
        request,
        "expenses.html",
        {
            "balances": [
                {"from_user_id": from_id, "to_user_id": to_id, "amount_cents": amount}
                for (from_id, to_id), amount in balances.items()
            ],
            "expenses": [dict(row) for row in rows],
            "members": [dict(row) for row in members],
            "usernames": usernames,
            "current_user": current_user,
        },
    )


@router.post("/expenses")
def create_expense(
    amount_cents: int = Form(...),
    description: str = Form(...),
    participant_user_ids: list[int] = Form(...),
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    try:
        add_expense(
            db,
            current_user.group_id,
            current_user.id,
            amount_cents,
            description,
            participant_user_ids,
        )
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return RedirectResponse(url="/expenses", status_code=303)


@router.post("/expenses/settle")
def settle_up(
    from_user_id: int = Form(...),
    to_user_id: int = Form(...),
    amount_cents: int = Form(...),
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
        settle(db, current_user.group_id, from_user_id, to_user_id, amount_cents)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return RedirectResponse(url="/expenses", status_code=303)
