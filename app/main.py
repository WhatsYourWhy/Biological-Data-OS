from fastapi import FastAPI

from app.api.router import api_router

app = FastAPI(title="Biological Data OS")
app.include_router(api_router)
