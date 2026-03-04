from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.router import api_router
from app.services.runtime import create_runtime_container


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.runtime_container = create_runtime_container()
    yield
    del app.state.runtime_container


app = FastAPI(title="Biological Data OS", lifespan=lifespan)
app.include_router(api_router)
