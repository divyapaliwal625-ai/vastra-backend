from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from models import ApiError
from routes.database_routes import router as database_router
from routes.recommendations import router as recommendations_router
from settings import get_settings


def allowed_origins() -> list[str]:
    settings = get_settings()
    return [origin.strip().rstrip("/") for origin in settings.frontend_origins.split(",") if origin.strip()]


app = FastAPI(
    title="VastraAI Recommendation API",
    version="1.0.0",
    description="Production FastAPI backend for AI clothing recommendations.",
    responses={500: {"model": ApiError}, 502: {"model": ApiError}},
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins(),
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(recommendations_router)
app.include_router(database_router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "VastraAI Recommendation API"}

@app.get("/")
def home():
    return {"message": "Backend working"}
