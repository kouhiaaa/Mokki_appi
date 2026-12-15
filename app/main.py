from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.db import get_connection, init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db(get_connection("mokki.db"))
    yield


app = FastAPI(lifespan=lifespan)


@app.get("/healthz")
def healthz() -> dict:
    return {"status": "ok"}
