from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.config import settings
from backend.router import router

app = FastAPI(
    title="UltraStar Processor",
    version="0.1.0",
    description="Convert YouTube URLs into UltraStar Deluxe .txt karaoke files.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Tighten for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api")


@app.on_event("startup")
async def startup() -> None:
    Path(settings.TMP_DIR).mkdir(parents=True, exist_ok=True)
