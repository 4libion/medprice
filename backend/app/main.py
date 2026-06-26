from fastapi import FastAPI

app = FastAPI(
    title="MedPrice API",
    version="0.1.0",
)


@app.get("/")
async def root():
    return {
        "message": "Welcome to MedPrice API",
    }


@app.get("/health")
async def health():
    return {
        "status": "ok",
    }