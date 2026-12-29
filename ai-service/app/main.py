from __future__ import annotations

from fastapi import FastAPI
from pydantic import BaseModel, Field

from app.model import detector

app = FastAPI(
    title="PharmaChain AI Anomaly Detection Service",
    version="1.0.0",
    description=(
        "Dual Isolation Forest + Autoencoder service for detecting unusual "
        "pharmaceutical supply chain transaction patterns."
    ),
)


class AnalyzeRequest(BaseModel):
    quantity: float = Field(..., gt=0)
    unit_price: float = Field(..., ge=0)
    total_price: float = Field(..., ge=0)
    transaction_frequency: float = Field(default=1.0, ge=0)
    medicine_type_code: float = Field(default=0.0, ge=0)
    sender_tx_count: float = Field(default=1.0, ge=0)
    receiver_tx_count: float = Field(default=1.0, ge=0)
    days_to_expiry: float = Field(default=365.0)
    hours_since_last_tx: float = Field(default=48.0, ge=0)
    threshold: float | None = Field(default=None, ge=0.0, le=1.0)


@app.on_event("startup")
def startup_event() -> None:
    detector.fit()


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "is_trained": detector.is_trained,
        "autoencoder_backend": detector.autoencoder_backend,
        "threshold": detector.threshold,
    }


@app.post("/analyze")
def analyze(payload: AnalyzeRequest) -> dict:
    features = payload.model_dump(exclude={"threshold"})
    return detector.score_one(features, threshold=payload.threshold)


@app.post("/retrain")
def retrain() -> dict:
    detector.fit()
    return {
        "message": "Models retrained on current baseline.",
        "autoencoder_backend": detector.autoencoder_backend,
    }
