"""Gateway service — Member 4. Routes are ready; implement the modules they call."""

from datetime import datetime

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from ajeer_contracts.common import View
from ajeer_contracts.gateway import (
    ChatRequest,
    ChatResponse,
    LoginRequest,
    LoginResponse,
    PhotoRecord,
    PhotoStage,
    Rental,
)
from ajeer_contracts.mock import load_fixture

from app import auth, db, storage
from app.agent import agent
from app.config import settings

app = FastAPI(title="AJEER Gateway")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.get("/health")
def health():
    return {"service": "gateway", "mock": settings.mock}


@app.post("/auth/login", response_model=LoginResponse)
def login(req: LoginRequest):
    if settings.mock:
        return load_fixture("gateway/login.json")
    return auth.login(req)


@app.post("/rentals", response_model=Rental)
def create_rental(rental: Rental):
    if settings.mock:
        return load_fixture("gateway/rental.json")
    return db.create_rental(rental)


@app.get("/rentals/{rental_id}", response_model=Rental)
def get_rental(rental_id: str):
    if settings.mock:
        return load_fixture("gateway/rental.json")
    return db.get_rental(rental_id)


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


@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    if settings.mock:
        return load_fixture("gateway/chat.json")
    return agent.run(req)
