"""Decision service — Member 3. Routes are ready; implement the functions in app/core/.

Plain code, no ML and no LLM: who pays and how much comes from the office's policy,
and the repair cost comes from the office (workshop invoice). AJEER never estimates it.
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from ajeer_contracts.decision import (
    CarSearchRequest,
    CarSearchResponse,
    DecideRequest,
    DecideResponse,
    FeeRequest,
    FeeResponse,
)
from ajeer_contracts.mock import load_fixture

from app.config import settings
from app.core import fees, rules, search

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


@app.post("/fees", response_model=FeeResponse)
def calc_fees(req: FeeRequest):
    if settings.mock:
        return load_fixture("decision/fees.json")
    try:
        return fees.calculate(req)
    except fees.MissingTerm as e:
        # A fee is never guessed: the office's policy must give the value.
        raise HTTPException(status_code=422, detail=str(e)) from e


@app.post("/search", response_model=CarSearchResponse)
def search_cars(req: CarSearchRequest):
    if settings.mock:
        return load_fixture("decision/search.json")
    return search.search(req)
