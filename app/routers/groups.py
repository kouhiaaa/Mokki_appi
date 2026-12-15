from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse

from app.deps import get_db, require_admin
from app.models import User
from app.rate_limit import limiter
from app.routers.auth import login_redirect_response
from app.services.group_service import (
    InvalidTokenError,
    create_group,
    create_invite_token,
    create_reset_token,
    redeem_invite_token,
    redeem_reset_token,
)

router = APIRouter()


@router.post("/groups")
def create_new_group(
    name: str = Form(...),
    admin_username: str = Form(...),
    admin_password: str = Form(...),
    db=Depends(get_db),
):
    _group_id, admin_user_id = create_group(db, name, admin_username, admin_password)
    return login_redirect_response(admin_user_id)


@router.get("/join/{token}")
def join_form(token: str):
    return HTMLResponse(
        f'<form method="post" action="/join/{token}">'
        '<input name="username" required>'
        '<input name="password" type="password" required>'
        '<button type="submit">Join</button></form>'
    )


@router.post("/join/{token}")
@limiter.limit("10/minute")
def join(
    request: Request,
    token: str,
    username: str = Form(...),
    password: str = Form(...),
    db=Depends(get_db),
):
    try:
        new_user_id = redeem_invite_token(db, token, username, password)
    except InvalidTokenError as exc:
        return HTMLResponse(str(exc), status_code=400)
    return login_redirect_response(new_user_id)


@router.post("/groups/invite")
def invite(current_user: User = Depends(require_admin), db=Depends(get_db)):
    token = create_invite_token(db, current_user.group_id, current_user.id)
    return JSONResponse({"token": token, "invite_url": f"/join/{token}"})


@router.post("/groups/reset-link")
def reset_link(
    target_user_id: int = Form(...),
    current_user: User = Depends(require_admin),
    db=Depends(get_db),
):
    try:
        token = create_reset_token(db, current_user, target_user_id)
    except PermissionError as exc:
        raise HTTPException(status_code=403) from exc
    return JSONResponse({"token": token, "reset_url": f"/reset/{token}"})


@router.get("/reset/{token}")
def reset_form(token: str):
    return HTMLResponse(
        f'<form method="post" action="/reset/{token}">'
        '<input name="new_password" type="password" required>'
        '<button type="submit">Reset password</button></form>'
    )


@router.post("/reset/{token}")
@limiter.limit("10/minute")
def reset(request: Request, token: str, new_password: str = Form(...), db=Depends(get_db)):
    try:
        redeem_reset_token(db, token, new_password)
    except InvalidTokenError as exc:
        return HTMLResponse(str(exc), status_code=400)
    return HTMLResponse("Password reset successfully. You may now log in.")
