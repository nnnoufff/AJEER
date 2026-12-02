"""Contracts for backend/gateway (Member 4). This is the only API the renter-facing chat uses."""

from datetime import datetime
from enum import Enum

from pydantic import BaseModel

from .common import Clause, InsuranceType, View


class Role(str, Enum):
    staff = "staff"
    renter = "renter"


# POST /auth/login
class LoginRequest(BaseModel):
    phone: str
    otp: str


class LoginResponse(BaseModel):
    token: str
    role: Role
    user_id: str


class RentalStatus(str, Enum):
    active = "active"
    returned = "returned"
    settled = "settled"
    disputed = "disputed"


# POST /rentals, GET /rentals/{rental_id}
class Rental(BaseModel):
    rental_id: str
    office_id: str
    renter_id: str
    car_make: str
    car_model: str
    car_year: int
    plate: str
    insurance_type: InsuranceType
    start_at: datetime
    end_at: datetime
    status: RentalStatus = RentalStatus.active


class PhotoStage(str, Enum):
    pickup = "pickup"
    return_ = "return"
    incident = "incident"  # photo the renter sends in chat during the rental


# POST /rentals/{rental_id}/photos  (multipart: stage, view, taken_at, lat, lng, device_id, photo)
class PhotoRecord(BaseModel):
    photo_id: str
    rental_id: str
    stage: PhotoStage
    view: View
    url: str  # path under the shared /data volume
    sha256: str
    taken_at: datetime
    lat: float
    lng: float
    device_id: str
    locked: bool = True


# POST /chat
class ChatRequest(BaseModel):
    rental_id: str
    message: str
    photo_url: str | None = None  # PhotoRecord.url of a photo uploaded with stage="incident"


class ChatResponse(BaseModel):
    answer: str
    clauses: list[Clause]
    tools_used: list[str]
    is_estimate: bool = True
    needs_staff: bool = False
