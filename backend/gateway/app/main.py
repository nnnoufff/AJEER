"""Gateway service — Member 4. Routes are ready; implement the modules they call.

In mock mode every route returns its fixture from contracts/fixtures/gateway/.
"""

from datetime import datetime

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from ajeer_contracts.common import View
from ajeer_contracts.gateway import (
    CarCategory,
    CarsResponse,
    ChatRequest,
    ChatResponse,
    Claim,
    ClaimStatus,
    LoginRequest,
    LoginResponse,
    PhotoRecord,
    PhotoStage,
    Rental,
    RentalStatus,
    ReviewDamageRequest,
)
from ajeer_contracts.mock import load_fixture

from app import auth, claims, db, storage
from app.agent import agent
from app.config import settings

app = FastAPI(title="AJEER Gateway")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


def _rental(status: RentalStatus) -> dict:
    return {**load_fixture("gateway/rental.json"), "status": status.value}


def _claim(status: ClaimStatus) -> dict:
    return {**load_fixture("gateway/claim.json"), "status": status.value}


@app.get("/health")
def health():
    return {"service": "gateway", "mock": settings.mock}


@app.post("/auth/login", response_model=LoginResponse)
def login(req: LoginRequest):
    if settings.mock:
        return load_fixture("gateway/login.json")
    return auth.login(req)


# ---------- Cars ----------

@app.get("/cars", response_model=CarsResponse)
def list_cars(company_id: str, start_at: datetime, end_at: datetime, category: CarCategory | None = None):
    if settings.mock:
        return load_fixture("gateway/cars.json")
    return db.available_cars(company_id, start_at, end_at, category)


# ---------- Rentals ----------

@app.post("/rentals", response_model=Rental)
def create_rental(rental: Rental):
    """Books the car and creates the Tajeer contract (mocked) -> contracted."""
    if settings.mock:
        return _rental(RentalStatus.contracted)
    return db.create_rental(rental)


@app.get("/rentals/{rental_id}", response_model=Rental)
def get_rental(rental_id: str):
    if settings.mock:
        return load_fixture("gateway/rental.json")
    return db.get_rental(rental_id)


@app.post("/rentals/{rental_id}/pickup/acknowledge", response_model=Rental)
def acknowledge_pickup(rental_id: str):
    """Renter acknowledged the pickup report -> active."""
    if settings.mock:
        return _rental(RentalStatus.active)
    return db.set_rental_status(rental_id, RentalStatus.active)


@app.post("/rentals/{rental_id}/photos", response_model=PhotoRecord)
async def upload_photo(
    rental_id: str,
    stage: PhotoStage = Form(...),
    view: View = Form(...),
    taken_at: datetime = Form(...),
    lat: float = Form(...),
    lng: float = Form(...),
    device_id: str = Form(...),
    photo: UploadFile = File(...),
):
    if settings.mock:
        return load_fixture("gateway/photo.json")
    return storage.lock_photo(rental_id, stage, view, await photo.read(), taken_at, lat, lng, device_id)


@app.post("/rentals/{rental_id}/return", response_model=Claim)
def complete_return(rental_id: str, traffic_accident: bool = False):
    """Return inspection done: compare photos, build the claim, rental -> returned."""
    if settings.mock:
        return load_fixture("gateway/claim.json")
    return claims.create_from_return(db.get_rental(rental_id), traffic_accident)


@app.post("/rentals/{rental_id}/close", response_model=Rental)
def close_rental(rental_id: str):
    """Close the contract in Tajeer (mocked), then rental -> closed."""
    if settings.mock:
        return _rental(RentalStatus.closed)
    return db.close_rental(rental_id)


# ---------- Claims ----------

@app.get("/rentals/{rental_id}/claim", response_model=Claim)
def get_claim(rental_id: str):
    if settings.mock:
        return load_fixture("gateway/claim.json")
    return claims.get_for_rental(rental_id)


@app.post("/claims/{claim_id}/damages/{damage_id}/review", response_model=Claim)
def review_damage(claim_id: str, damage_id: str, req: ReviewDamageRequest):
    if settings.mock:
        return load_fixture("gateway/claim.json")
    return claims.review_damage(claim_id, damage_id, req.confirmed, staff_id="TODO-from-token")


@app.post("/claims/{claim_id}/approve", response_model=Claim)
def approve_claim(claim_id: str):
    if settings.mock:
        return _claim(ClaimStatus.staff_approved)
    return claims.approve(claim_id, staff_id="TODO-from-token")


@app.post("/claims/{claim_id}/accept", response_model=Claim)
def accept_claim(claim_id: str):
    if settings.mock:
        return _claim(ClaimStatus.closed)
    return claims.accept(claim_id, renter_id="TODO-from-token")


@app.post("/claims/{claim_id}/dispute", response_model=Claim)
def dispute_claim(claim_id: str):
    if settings.mock:
        return _claim(ClaimStatus.disputed)
    return claims.dispute(claim_id, renter_id="TODO-from-token")


# ---------- Ask AJEER ----------

@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    if settings.mock:
        return load_fixture("gateway/chat.json")
    return agent.run(req)
