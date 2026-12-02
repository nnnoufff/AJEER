"""Before/after change detection — Member 1."""

from ajeer_contracts.common import View
from ajeer_contracts.vision import Damage


def align_images(pickup_image: bytes, return_image: bytes) -> bytes:
    """Align the return photo to the pickup photo (feature matching + homography)."""
    raise NotImplementedError


def match_damages(before: list[Damage], after: list[Damage], iou_threshold: float = 0.3) -> list[Damage]:
    """Mark each damage in `after` as is_new=True/False by matching it to `before`."""
    raise NotImplementedError


def compare_rental(pickup_photos: dict[View, str], return_photos: dict[View, str]) -> list[Damage]:
    """Full comparison for one rental across all 8 views."""
    raise NotImplementedError
