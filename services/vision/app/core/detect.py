"""Damage segmentation — Member 1."""

from ajeer_contracts.common import View
from ajeer_contracts.vision import Damage


def load_model(model_path: str):
    """Load the trained segmentation model (YOLOv8-seg or Mask R-CNN) once at startup."""
    raise NotImplementedError


def segment_damages(image_bytes: bytes, view: View) -> list[Damage]:
    """Detect every damage in one photo. Returns Damage objects with is_new=None."""
    raise NotImplementedError


def map_to_part(bbox: list[int], view: View) -> str:
    """Map a damage location to a car part name, e.g. 'rear_door_left'."""
    raise NotImplementedError
