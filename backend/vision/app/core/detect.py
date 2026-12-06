"""Damage segmentation — Member 1.

The model is a YOLOv8-seg (ultralytics) checkpoint trained on our DamageType classes
(see scripts/train.py). Anything with a `predict(image_bgr) -> list[RawDetection]` method
can stand in for it, which is how tests run without weights.

Coordinates: every bbox is [x1, y1, x2, y2] in pixels of the photo *after* EXIF rotation,
which is how browsers display it, so the frontend can draw the box on the same photo.
"""

from __future__ import annotations

import io
import logging
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Protocol

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from ajeer_contracts.common import DamageType, Severity, View
from ajeer_contracts.vision import Damage

from app.config import settings

log = logging.getLogger("vision.detect")

# Images are capped to this long side before inference (phones send 12+ MP photos).
MAX_SIDE = 2048


class ModelNotLoaded(RuntimeError):
    """The service runs with MOCK=false but no model weights could be loaded."""


class BadImage(ValueError):
    """The uploaded bytes are not a readable image."""


@dataclass
class RawDetection:
    label: str  # class name as the model knows it, e.g. "glass shatter"
    score: float  # 0..1
    bbox: list[int]  # [x1, y1, x2, y2] pixels
    mask_area: float | None = None  # pixels covered by the mask (None for box-only models)


class DamageModel(Protocol):
    def predict(self, image_bgr: np.ndarray) -> list[RawDetection]: ...


# ---------- class names -> DamageType ----------

# Our own training classes use the DamageType values directly. The synonyms cover CarDD
# ("glass shatter", "lamp broken") and common Roboflow sets. Anything else (e.g. CarDD
# "tire flat") is not a DamageType and is dropped.
_LABEL_MAP: dict[str, DamageType] = {
    "scratch": DamageType.scratch, "scratches": DamageType.scratch,
    "dent": DamageType.dent, "dents": DamageType.dent,
    "crack": DamageType.crack, "cracks": DamageType.crack,
    "broken glass": DamageType.broken_glass, "glass shatter": DamageType.broken_glass,
    "shattered glass": DamageType.broken_glass, "glass broken": DamageType.broken_glass,
    "broken lamp": DamageType.broken_lamp, "lamp broken": DamageType.broken_lamp,
    "broken light": DamageType.broken_lamp, "broken headlight": DamageType.broken_lamp,
    "broken taillight": DamageType.broken_lamp,
    "paint damage": DamageType.paint_damage, "paint": DamageType.paint_damage,
    "paint chip": DamageType.paint_damage, "paint peel": DamageType.paint_damage,
}


def to_damage_type(label: str) -> DamageType | None:
    key = re.sub(r"[\s_\-]+", " ", label.strip().lower())
    return _LABEL_MAP.get(key)


# ---------- severity ----------

# Fractions of the photo area. Placeholders until the branch visit tells us which sizes
# offices actually charge for (research task in MEMBER_1_VISION.md).
SEVERE_AREA = 0.04
MEDIUM_AREA = 0.01
_ALWAYS_AT_LEAST_MEDIUM = {DamageType.crack, DamageType.broken_glass, DamageType.broken_lamp}


def severity_for(damage_type: DamageType, area_fraction: float) -> Severity:
    if area_fraction >= SEVERE_AREA:
        return Severity.severe
    if area_fraction >= MEDIUM_AREA or damage_type in _ALWAYS_AT_LEAST_MEDIUM:
        return Severity.medium
    return Severity.minor


# ---------- model ----------

class UltralyticsSegModel:
    """Wraps an ultralytics YOLO(-seg) checkpoint."""

    def __init__(self, model_path: str, device: str = "cpu", imgsz: int | None = None, min_score: float = 0.25):
        from ultralytics import YOLO  # heavy import, only when a real model is used

        self.model = YOLO(model_path)
        self.names: dict[int, str] = dict(self.model.names)
        # Infer at the training size unless VISION_IMGSZ says otherwise.
        trained = self.model.overrides.get("imgsz")
        if isinstance(trained, (list, tuple)):
            trained = max(trained)
        self.imgsz = int(imgsz or trained or 640)
        self.device, self.min_score = device, min_score
        log.info("model %s: classes=%s imgsz=%s", model_path, list(self.names.values()), self.imgsz)

    def predict(self, image_bgr: np.ndarray) -> list[RawDetection]:
        result = self.model.predict(
            image_bgr, imgsz=self.imgsz, conf=self.min_score, device=self.device, verbose=False, retina_masks=False
        )[0]
        boxes = result.boxes
        if boxes is None or len(boxes) == 0:
            return []
        xyxy = boxes.xyxy.cpu().numpy()
        scores = boxes.conf.cpu().numpy()
        classes = boxes.cls.cpu().numpy().astype(int)
        areas: list[float | None] = [None] * len(xyxy)
        if result.masks is not None:
            # Masks come at inference resolution: scale the pixel count back to the original photo.
            m = result.masks.data.cpu().numpy()
            mh, mw = m.shape[1:]
            h, w = image_bgr.shape[:2]
            scale = (h * w) / float(mh * mw)
            areas = [float(x.sum()) * scale for x in m]
        return [
            RawDetection(self.names.get(c, str(c)), float(s), [int(round(v)) for v in b], a)
            for b, s, c, a in zip(xyxy, scores, classes, areas)
        ]


def load_model(model_path: str):
    """Load the trained segmentation model (YOLOv8-seg) once at startup."""
    if not Path(model_path).is_file():
        raise ModelNotLoaded(f"model weights not found at {model_path} (set VISION_MODEL_PATH)")
    model = UltralyticsSegModel(model_path, device=settings.device, imgsz=settings.imgsz, min_score=settings.min_score)
    unknown = [n for n in model.names.values() if to_damage_type(n) is None]
    if unknown:
        log.warning("model classes not mapped to DamageType (they will be dropped): %s", unknown)
    return model


_model: DamageModel | None = None


def set_model(model: DamageModel | None) -> None:
    """Install the model used by segment_damages (startup, tests)."""
    global _model
    _model = model
    _cached_default.cache_clear()


@lru_cache(maxsize=1)
def _cached_default() -> DamageModel:
    return load_model(settings.model_path)


def get_model() -> DamageModel:
    if _model is not None:
        return _model
    try:
        return _cached_default()
    except ModelNotLoaded:
        raise
    except Exception as e:  # corrupt weights, ultralytics missing, ...
        raise ModelNotLoaded(f"could not load model from {settings.model_path}: {e}") from e


# ---------- car locator ----------

# COCO classes that are a vehicle body: car, bus, truck.
_VEHICLE_CLASSES = {2, 5, 7}


class CarLocator(Protocol):
    def locate(self, image_bgr: np.ndarray) -> list[int] | None: ...


class UltralyticsCarLocator:
    """Finds the main vehicle in the photo with a COCO-pretrained YOLO (largest vehicle box)."""

    def __init__(self, model_path: str, device: str = "cpu"):
        from ultralytics import YOLO

        self.model = YOLO(model_path)
        self.device = device

    def locate(self, image_bgr: np.ndarray) -> list[int] | None:
        r = self.model.predict(image_bgr, imgsz=640, conf=0.3, device=self.device, verbose=False)[0]
        if r.boxes is None or len(r.boxes) == 0:
            return None
        best, best_area = None, 0.0
        for b, c in zip(r.boxes.xyxy.cpu().numpy(), r.boxes.cls.cpu().numpy().astype(int)):
            area = float((b[2] - b[0]) * (b[3] - b[1]))
            if c in _VEHICLE_CLASSES and area > best_area:
                best, best_area = [int(round(v)) for v in b], area
        return best


# None = not loaded yet, False = turned off (VISION_CAR_FILTER=false, tests, or failed to load).
_car_locator: CarLocator | None | bool = None


def set_car_locator(locator: CarLocator | None | bool) -> None:
    global _car_locator
    _car_locator = locator


def get_car_locator() -> CarLocator | None:
    global _car_locator
    if _car_locator is None:
        if not settings.car_filter:
            _car_locator = False
        else:
            try:
                _car_locator = UltralyticsCarLocator(settings.car_model, settings.device)
                log.info("car filter on (%s)", settings.car_model)
            except Exception as e:  # no internet for the first download, ...: run without the filter
                log.warning("car filter off, could not load %s: %s", settings.car_model, e)
                _car_locator = False
    return _car_locator or None


def _inside(box: list[int], region: list[int]) -> float:
    """Share of `box` that lies inside `region`."""
    iw = min(box[2], region[2]) - max(box[0], region[0])
    ih = min(box[3], region[3]) - max(box[1], region[1])
    area = max(1, (box[2] - box[0]) * (box[3] - box[1]))
    return max(0, iw) * max(0, ih) / area


def on_car(raw: list[RawDetection], car_box: list[int] | None, min_overlap: float | None = None) -> list[RawDetection]:
    """Drop detections that are mostly off the car (no car found -> keep everything)."""
    if car_box is None:
        return raw
    min_overlap = settings.car_overlap if min_overlap is None else min_overlap
    # A little margin: mirrors and bumpers sit on the edge of the vehicle box.
    mx = 0.03 * (car_box[2] - car_box[0])
    my = 0.03 * (car_box[3] - car_box[1])
    region = [car_box[0] - mx, car_box[1] - my, car_box[2] + mx, car_box[3] + my]
    return [d for d in raw if _inside(d.bbox, region) >= min_overlap]


# ---------- images ----------

def decode_image(image_bytes: bytes) -> np.ndarray:
    """Bytes -> BGR array, EXIF-rotated like a browser shows it, long side capped at MAX_SIDE.
    Use `decode_image_with_scale` when you need to map pixels back to the original photo."""
    return decode_image_with_scale(image_bytes)[0]


def decode_image_with_scale(image_bytes: bytes) -> tuple[np.ndarray, float]:
    try:
        img = Image.open(io.BytesIO(image_bytes))
        img = ImageOps.exif_transpose(img).convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError) as e:
        raise BadImage(f"not a readable image: {e}") from e
    scale = 1.0
    if max(img.size) > MAX_SIDE:
        scale = MAX_SIDE / max(img.size)
        img = img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)
    return np.asarray(img)[:, :, ::-1].copy(), scale


# ---------- parts ----------

def _bands(x: float, edges: list[float]) -> int:
    return sum(x >= e for e in edges)


def map_to_part(bbox: list[int], view: View, image_size: tuple[int, int] | None = None) -> str:
    """Map a damage location to a car part name, e.g. 'rear_door_left'.

    Uses where the bbox centre falls in the photo, assuming the guided framing of the
    capture page (whole car side in frame, car filling most of the width).
    `image_size` is (width, height); without it the bbox is read against a 1280x960 photo.
    Orientation (photographer facing the car):
      left: car front on the image left · right: car front on the image right
      front: car's right on the image left · rear: car's left on the image left
      front_left: front face left half, left side right half (and mirrored for the others)
    """
    w, h = image_size or (1280, 960)
    cx = min(max((bbox[0] + bbox[2]) / 2 / w, 0.0), 1.0)
    cy = min(max((bbox[1] + bbox[3]) / 2 / h, 0.0), 1.0)
    view = View(view)

    if view in (View.left, View.right):
        side = view.value
        t = cx if view is View.left else 1 - cx  # 0 = front of the car, 1 = rear
        band = _bands(t, [0.12, 0.30, 0.50, 0.70, 0.88])
        if cy >= 0.82 and band in (1, 4):
            return f"{'front' if band == 1 else 'rear'}_wheel_{side}"
        if cy >= 0.82 and band in (2, 3):
            return f"rocker_panel_{side}"
        if cy < 0.40 and band in (2, 3):
            return f"{'front' if band == 2 else 'rear'}_window_{side}"
        return [
            f"front_bumper_{side}", f"front_fender_{side}", f"front_door_{side}",
            f"rear_door_{side}", f"rear_quarter_panel_{side}", f"rear_bumper_{side}",
        ][band]

    if view in (View.front, View.rear):
        end = view.value
        # Which side of the car is on the image left?
        img_left_side = "right" if view is View.front else "left"
        img_right_side = "left" if view is View.front else "right"
        col = _bands(cx, [0.28, 0.72])
        side = [img_left_side, None, img_right_side][col]
        if cy < 0.33:
            return "windshield" if view is View.front else "rear_window"
        if cy < 0.58:
            if side:
                return f"{'headlight' if view is View.front else 'taillight'}_{side}"
            return "hood" if view is View.front else "trunk"
        return f"{end}_bumper" + (f"_{side}" if side else "")

    # Diagonal views: one half shows the end of the car, the other half its side.
    end = "front" if view.value.startswith("front") else "rear"
    side = "left" if view.value.endswith("left") else "right"
    end_on_left = view in (View.front_left, View.rear_right)
    on_end = (cx < 0.45) if end_on_left else (cx >= 0.55)
    if on_end:
        if cy < 0.33:
            return "windshield" if end == "front" else "rear_window"
        if cy < 0.58:
            return f"{'headlight' if end == 'front' else 'taillight'}_{side}"
        return f"{end}_bumper_{side}"
    if cy >= 0.82:
        return f"{end}_wheel_{side}"
    if cy < 0.40:
        return f"{end}_window_{side}"
    return f"{end}_fender_{side}" if end == "front" else f"rear_quarter_panel_{side}"


# ---------- detection ----------

_SIDES = ("left", "right")


def refine_part(part: str, damage_type: DamageType, view: View) -> str:
    """A broken lamp is on a light and broken glass is on a window, whatever the box position says."""
    side = next((s for s in _SIDES if part.endswith("_" + s)), None)
    front = view.value.startswith("front") or "front" in part
    if damage_type is DamageType.broken_lamp and "light" not in part:
        lamp = "headlight" if front else "taillight"
        if side is None and view in (View.front, View.rear):
            return lamp  # box in the middle: we know it is a lamp, not which side
        return f"{lamp}_{side or ('left' if 'left' in view.value else 'right')}"
    if damage_type is DamageType.broken_glass and not any(w in part for w in ("window", "windshield")):
        if view is View.front or (view.value.startswith("front") and side is None):
            return "windshield"
        if view is View.rear:
            return "rear_window"
        side = side or ("left" if "left" in view.value else "right")
        return f"{'front' if front else 'rear'}_window_{side}"
    return part


def detections_to_damages(
    raw: list[RawDetection], view: View, image_size: tuple[int, int], scale: float = 1.0, car_box: list[int] | None = None
) -> list[Damage]:
    """RawDetection (in inference pixels) -> contract Damage (in original-photo pixels).
    With `car_box` (inference pixels) the part is read relative to the car, not the whole photo."""
    w, h = image_size  # inference image size
    damages: list[Damage] = []
    for det in sorted(raw, key=lambda d: d.score, reverse=True):
        dtype = to_damage_type(det.label)
        if dtype is None or det.score < max(settings.min_score, settings.class_min_score.get(dtype.value, 0.0)):
            continue
        x1, y1, x2, y2 = det.bbox
        x1, x2 = sorted((max(0, min(w, x1)), max(0, min(w, x2))))
        y1, y2 = sorted((max(0, min(h, y1)), max(0, min(h, y2))))
        if x2 - x1 < 2 or y2 - y1 < 2:
            continue
        area = det.mask_area if det.mask_area is not None else float((x2 - x1) * (y2 - y1))
        box = [x1, y1, x2, y2]
        out_box = [int(round(v / scale)) for v in box] if scale != 1.0 else box
        orig_size = (round(w / scale), round(h / scale))
        damages.append(
            Damage(
                damage_id=f"{view.value}-{len(damages) + 1:02d}",
                view=view,
                part=refine_part(_part(box, view, (w, h), car_box), dtype, view),
                type=dtype,
                severity=severity_for(dtype, area / float(w * h)),
                bbox=out_box,
                confidence=round(min(max(det.score, 0.0), 1.0), 3),
                is_new=None,
            )
        )
    return damages


def _part(box: list[int], view: View, size: tuple[int, int], car_box: list[int] | None) -> str:
    if car_box is None:
        return map_to_part(box, view, size)
    cw, ch = max(1, car_box[2] - car_box[0]), max(1, car_box[3] - car_box[1])
    rel = [box[0] - car_box[0], box[1] - car_box[1], box[2] - car_box[0], box[3] - car_box[1]]
    return map_to_part(rel, view, (cw, ch))


def detect_image(image: np.ndarray, scale: float, view: View) -> list[Damage]:
    """Run the damage model (and the car filter) on a decoded image."""
    raw = get_model().predict(image)
    locator = get_car_locator()
    car_box = locator.locate(image) if (locator and raw) else None
    raw = on_car(raw, car_box)
    h, w = image.shape[:2]
    return detections_to_damages(raw, view, (w, h), scale, car_box)


def segment_damages(image_bytes: bytes, view: View) -> list[Damage]:
    """Detect every damage in one photo. Returns Damage objects with is_new=None."""
    view = View(view)
    image, scale = decode_image_with_scale(image_bytes)
    return detect_image(image, scale, view)
