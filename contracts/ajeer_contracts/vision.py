"""Contracts for services/vision (Member 1)."""

from pydantic import BaseModel, Field

from .common import DamageType, Severity, View


class Damage(BaseModel):
    damage_id: str
    view: View
    part: str  # e.g. "rear_door_left"
    type: DamageType
    severity: Severity
    bbox: list[int] = Field(min_length=4, max_length=4)  # [x1, y1, x2, y2] in pixels
    confidence: float = Field(ge=0, le=1)
    is_new: bool | None = None  # set by /compare; None when unknown
    photo_before: str | None = None
    photo_after: str | None = None


# POST /inspect  (multipart: rental_id, view, photo)
class InspectResponse(BaseModel):
    rental_id: str
    view: View
    damages: list[Damage]


# POST /compare
class CompareRequest(BaseModel):
    rental_id: str
    pickup_photos: dict[View, str]  # view -> stored photo URL
    return_photos: dict[View, str]


class CompareResponse(BaseModel):
    rental_id: str
    damages: list[Damage]  # every damage found at return, with is_new set
