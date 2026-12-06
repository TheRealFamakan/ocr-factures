"""Application FastAPI du projet OCR de factures."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from commun.config import reglages
from application.backend.routes import router

app = FastAPI(title="OCR de factures", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[reglages.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
