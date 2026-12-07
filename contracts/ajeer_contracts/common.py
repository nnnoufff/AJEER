from enum import Enum

from pydantic import BaseModel, Field


class View(str, Enum):
    front = "front"
    rear = "rear"
    right = "right"
    left = "left"
    front_right = "front_right"
    front_left = "front_left"
    rear_right = "rear_right"
    rear_left = "rear_left"


class DamageType(str, Enum):
    scratch = "scratch"
    dent = "dent"
    crack = "crack"
    broken_glass = "broken_glass"
    broken_lamp = "broken_lamp"
    paint_damage = "paint_damage"


class Severity(str, Enum):
    minor = "minor"
    medium = "medium"
    severe = "severe"


class InsuranceType(str, Enum):
    comprehensive = "comprehensive"
    third_party = "third_party"


class Clause(BaseModel):
    """A policy clause used as evidence for an answer or decision."""

    ref: str  # e.g. "Policy §4.2"
    text: str


# ---------- Marketplace: offices and their cars (used by gateway and decision) ----------

class Company(BaseModel):
    """A rental office on the AJEER marketplace. Each office has its own policy (policy service, by company_id)."""

    company_id: str  # e.g. "CO-01"
    name: str
    city: str
    address: str


class CarStatus(str, Enum):
    """Stored on the car. Availability for given dates is NOT a status: it is computed from bookings."""

    available = "available"
    rented = "rented"
    awaiting_review = "awaiting_review"  # returned, the office has not approved the return report yet
    maintenance = "maintenance"


class CarCategory(str, Enum):
    sedan = "sedan"
    suv = "suv"
    family = "family"


class Car(BaseModel):
    car_id: str
    company_id: str
    make: str
    model: str
    year: int
    plate: str
    category: CarCategory
    seats: int
    daily_rate_sar: float
    status: CarStatus = CarStatus.available
    tank_liters: int | None = Field(default=None, gt=0)  # fuel tank size: missing fuel is charged per eighth of it
    photo_urls: list[str] = []  # photos the office uploaded (POST /cars/{car_id}/photos), first one is the cover
