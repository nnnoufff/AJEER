"""Decision service — Member 3. Routes are ready; implement the functions in app/core/."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from ajeer_contracts.decision import (
    DecideRequest,
    DecideResponse,
    EstimateRequest,
    EstimateResponse,
    FeeRequest,
    FeeResponse,
)
from ajeer_contracts.mock import load_fixture

from app.config import settings
from app.core import cost, fees, rules

app = FastAPI(title="AJEER Decision")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.get("/health")
def health():
    return {"service": "decision", "mock": settings.mock}


@app.post("/decide", response_model=DecideResponse)
def decide(req: DecideRequest):
    if settings.mock:
        return load_fixture("decision/decide.json")
    return rules.decide(req)


@app.post("/estimate", response_model=EstimateResponse)
def estimate(req: EstimateRequest):
    if settings.mock:
        return load_fixture("decision/estimate.json")
    return cost.estimate(req)


@app.post("/fees", response_model=FeeResponse)
def calc_fees(req: FeeRequest):
    if settings.mock:
        return load_fixture("decision/fees.json")
    return fees.calculate(req)
