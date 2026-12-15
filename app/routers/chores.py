from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse, RedirectResponse

from app.deps import get_current_user, get_db
from app.models import User
from app.services.chore_service import claim_chore, list_chores_with_history

router = APIRouter()


@router.get("/chores")
def view_chores(current_user: User = Depends(get_current_user), db=Depends(get_db)):
    return JSONResponse(list_chores_with_history(db, current_user.group_id))


@router.post("/chores/{chore_id}/claim")
def claim(
    chore_id: int,
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    try:
        claim_chore(db, current_user.group_id, chore_id, current_user.id)
    except LookupError as exc:
        raise HTTPException(status_code=404) from exc
    return RedirectResponse(url="/chores", status_code=303)
