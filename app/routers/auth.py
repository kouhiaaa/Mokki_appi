from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse

from app.deps import get_db, templates
from app.rate_limit import limiter
from app.services.auth_service import authenticate, create_session_cookie

router = APIRouter()

SESSION_COOKIE_NAME = "session"


def login_redirect_response(user_id: int, location: str = "/calendar") -> RedirectResponse:
    """Build the "you're logged in" response: a redirect carrying the signed
    session cookie. Shared by every handler that logs a user in (login,
    group creation, invite redemption) so cookie-setting stays consistent."""
    response = RedirectResponse(url=location, status_code=303)
    response.set_cookie(
        SESSION_COOKIE_NAME,
        create_session_cookie(user_id),
        httponly=True,
        secure=True,
        samesite="lax",
    )
    return response


@router.get("/login")
def login_form(request: Request):
    return templates.TemplateResponse(request, "login.html", {})


@router.post("/login")
@limiter.limit("10/minute")
def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db=Depends(get_db),
):
    user = authenticate(db, username, password)
    if user is None:
        return templates.TemplateResponse(
            request,
            "login.html",
            {"error": "Väärä käyttäjätunnus tai salasana."},
            status_code=401,
        )
    return login_redirect_response(user.id)


@router.post("/logout")
def logout():
    response = RedirectResponse(url="/login", status_code=303)
    response.delete_cookie(SESSION_COOKIE_NAME)
    return response
