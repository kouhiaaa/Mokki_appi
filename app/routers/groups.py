from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse

from app.deps import get_db, require_admin, templates
from app.models import User
from app.rate_limit import limiter
from app.routers.auth import login_redirect_response
from app.services.group_service import (
    InvalidTokenError,
    UsernameTakenError,
    create_group,
    create_invite_token,
    create_reset_token,
    deactivate_member,
    redeem_invite_token,
    redeem_reset_token,
)

router = APIRouter()


@router.get("/groups")
def create_group_form(request: Request):
    return templates.TemplateResponse(request, "create_group.html", {})


@router.post("/groups")
@limiter.limit("10/minute")
def create_new_group(
    request: Request,
    name: str = Form(...),
    admin_username: str = Form(...),
    admin_password: str = Form(...),
    db=Depends(get_db),
):
    try:
        _group_id, admin_user_id = create_group(db, name, admin_username, admin_password)
    except (UsernameTakenError, ValueError) as exc:
        return templates.TemplateResponse(
            request, "create_group.html", {"error": str(exc)}, status_code=400
        )
    return login_redirect_response(admin_user_id)


@router.get("/join/{token}")
def join_form(request: Request, token: str):
    # Rendered through Jinja2 (autoescaped), not an f-string: `token` is
    # attacker-controlled (it comes straight from the URL path, and the
    # spec's invite-delivery workflow is pasting this link into WhatsApp),
    # so it must never be interpolated into HTML unescaped.
    return templates.TemplateResponse(request, "join.html", {"token": token})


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
    except (InvalidTokenError, UsernameTakenError, ValueError) as exc:
        return templates.TemplateResponse(
            request, "join.html", {"token": token, "error": str(exc)}, status_code=400
        )
    return login_redirect_response(new_user_id)


@router.post("/groups/invite")
def invite(current_user: User = Depends(require_admin), db=Depends(get_db)):
    token = create_invite_token(db, current_user.group_id, current_user.id)
    return JSONResponse({"token": token, "invite_url": f"/join/{token}"})


def _group_members(db, group_id: int) -> list[dict]:
    # Only active members: a removed member shouldn't appear in the admin
    # panel as someone you can still invite-reset or (further) remove.
    rows = db.execute(
        "SELECT id, username FROM users WHERE group_id = ? AND is_active = 1 "
        "ORDER BY username",
        (group_id,),
    ).fetchall()
    return [dict(row) for row in rows]


@router.get("/admin")
def admin_panel(
    request: Request,
    current_user: User = Depends(require_admin),
    db=Depends(get_db),
):
    return templates.TemplateResponse(
        request,
        "admin.html",
        {
            "current_user": current_user,
            "members": _group_members(db, current_user.group_id),
        },
    )


@router.post("/admin/invite")
def admin_invite(
    request: Request,
    current_user: User = Depends(require_admin),
    db=Depends(get_db),
):
    # Deliberately does not touch/reuse the JSON /groups/invite endpoint
    # above: this re-renders admin.html (rather than redirecting), since
    # a redirect would lose the one-time-displayed token.
    token = create_invite_token(db, current_user.group_id, current_user.id)
    return templates.TemplateResponse(
        request,
        "admin.html",
        {
            "current_user": current_user,
            "members": _group_members(db, current_user.group_id),
            "generated_invite_url": f"/join/{token}",
        },
    )


@router.post("/admin/reset-link")
def admin_reset_link(
    request: Request,
    target_user_id: int = Form(...),
    current_user: User = Depends(require_admin),
    db=Depends(get_db),
):
    # Deliberately does not touch/reuse the JSON /groups/reset-link
    # endpoint above; same reasoning as admin_invite.
    try:
        token = create_reset_token(db, current_user, target_user_id)
    except PermissionError as exc:
        raise HTTPException(status_code=403) from exc
    return templates.TemplateResponse(
        request,
        "admin.html",
        {
            "current_user": current_user,
            "members": _group_members(db, current_user.group_id),
            "generated_reset_url": f"/reset/{token}",
        },
    )


@router.post("/admin/members/{user_id}/remove")
def admin_remove_member(
    request: Request,
    user_id: int,
    current_user: User = Depends(require_admin),
    db=Depends(get_db),
):
    try:
        deactivate_member(db, current_user, user_id)
    except PermissionError as exc:
        raise HTTPException(status_code=403) from exc
    except ValueError as exc:
        return templates.TemplateResponse(
            request,
            "admin.html",
            {
                "current_user": current_user,
                "members": _group_members(db, current_user.group_id),
                "error": str(exc),
            },
            status_code=400,
        )
    return templates.TemplateResponse(
        request,
        "admin.html",
        {
            "current_user": current_user,
            "members": _group_members(db, current_user.group_id),
        },
    )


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
def reset_form(request: Request, token: str):
    # Rendered through Jinja2 (autoescaped) for the same reason as
    # join_form above: `token` is attacker-controlled.
    return templates.TemplateResponse(request, "reset.html", {"token": token})


@router.post("/reset/{token}")
@limiter.limit("10/minute")
def reset(request: Request, token: str, new_password: str = Form(...), db=Depends(get_db)):
    try:
        redeem_reset_token(db, token, new_password)
    except (InvalidTokenError, ValueError) as exc:
        return templates.TemplateResponse(
            request, "reset.html", {"token": token, "error": str(exc)}, status_code=400
        )
    return HTMLResponse("Password reset successfully. You may now log in.")
