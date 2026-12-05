"""Tamper-proof photo storage — Member 4."""

from datetime import datetime

from ajeer_contracts.common import View
from ajeer_contracts.gateway import PhotoRecord, PhotoStage, PhotoStatus


def lock_photo(
    rental_id: str,
    stage: PhotoStage,
    view: View,
    image_bytes: bytes,
    taken_at: datetime,
    lat: float,
    lng: float,
    device_id: str,
) -> PhotoRecord:
    """Hash, store write-once, record metadata, write an audit log entry."""
    raise NotImplementedError


def verify_photo(photo_id: str) -> PhotoStatus:
    """Recompute the hash and compare it with the stored one.
    Mismatch -> PhotoStatus.tampered: write an audit log entry; the photo is excluded from charging."""
    raise NotImplementedError


def audit(event: str, actor_id: str, details: dict) -> None:
    """Append-only audit log."""
    raise NotImplementedError
