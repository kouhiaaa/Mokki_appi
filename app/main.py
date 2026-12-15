from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.db import get_connection, init_db
from app.deps import db_path
from app.rate_limit import limiter
from app.routers import auth, calendar, chores, expenses, groups, maintenance


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db(get_connection(db_path()))
    yield


app = FastAPI(lifespan=lifespan)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


@app.exception_handler(HTTPException)
async def redirect_unauthenticated_browser_navigation_to_login(
    request: Request, exc: HTTPException
):
    # get_current_user (app/deps.py) raises a bare 401 for any
    # unauthenticated request. That's fine for API-style POSTs, but a
    # browser GET to a protected page (calendar/chores/maintenance/
    # expenses) should land the user on the login page instead of
    # showing them raw 401 JSON they have no way to act on. Scoped to
    # GET so POST handlers keep their existing 401 behavior.
    if exc.status_code == 401 and request.method == "GET":
        return RedirectResponse(url="/login", status_code=303)
    return await http_exception_handler(request, exc)


app.mount("/static", StaticFiles(directory="app/static"), name="static")

app.include_router(auth.router)
app.include_router(groups.router)
app.include_router(calendar.router)
app.include_router(chores.router)
app.include_router(maintenance.router)
app.include_router(expenses.router)


@app.get("/")
def index():
    # The PWA manifest's start_url is "/", so an installed PWA needs a
    # real route here instead of a 404. /calendar itself redirects to
    # /login (via the handler above) if the user isn't authenticated.
    return RedirectResponse(url="/calendar", status_code=303)


@app.get("/healthz")
def healthz() -> dict:
    return {"status": "ok"}
