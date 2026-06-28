from fastapi import FastAPI
from sqlalchemy import text

from app.api.v1 import router as api_router
from app.db.session import engine

app = FastAPI(
    title="MedPrice API",
    version="0.1.0",
)

app.include_router(api_router)


@app.get("/health")
async def health():
    return {
        "status": "ok",
    }


@app.get("/health/db")
async def health_db():
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))

    return {"database": "ok"}
