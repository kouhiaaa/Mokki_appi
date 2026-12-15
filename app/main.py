from contextlib import asynccontextmanager

from fastapi import FastAPI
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

app.mount("/static", StaticFiles(directory="app/static"), name="static")

app.include_router(auth.router)
app.include_router(groups.router)
app.include_router(calendar.router)
app.include_router(chores.router)
app.include_router(maintenance.router)
app.include_router(expenses.router)


@app.get("/healthz")
def healthz() -> dict:
    return {"status": "ok"}
