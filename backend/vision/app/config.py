import os


def _float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except ValueError:
        return default


def _class_scores(raw: str) -> dict[str, float]:
    """"broken_glass:0.8,broken_lamp:0.9" -> {"broken_glass": 0.8, "broken_lamp": 0.9}"""
    out = {}
    for part in raw.split(","):
        if ":" in part:
            k, v = part.split(":", 1)
            try:
                out[k.strip()] = float(v)
            except ValueError:
                pass
    return out


class Settings:
    mock: bool = os.getenv("MOCK", "true").lower() == "true"
    model_path: str = os.getenv("VISION_MODEL_PATH", "/data/models/damage-seg.pt")
    # /compare only reads photos under this folder (the shared /data volume).
    photo_root: str = os.getenv("VISION_PHOTO_ROOT", "/data")
    # Detections below this score are dropped before they reach the gateway. 0.4 drops the weak
    # hits seen on clean cars in real tests (0.29); anything kept below the gateway's
    # CONFIDENCE_THRESHOLD still goes to staff review, never charged.
    min_score: float = _float("VISION_MIN_SCORE", 0.4)
    # Stricter minimum per damage type (DamageType values). Reflections on clean glass and
    # headlights were read as broken glass (0.47, 0.73) and a broken lamp (0.86) in real tests.
    # Tune from scripts/review_eval.py results. Empty string = same minimum for every type.
    class_min_score: dict[str, float] = _class_scores(os.getenv("VISION_CLASS_MIN_SCORE", "broken_glass:0.8,broken_lamp:0.9"))
    # Inference image size (YOLO imgsz). Unset = the size the model was trained at (read from the weights).
    imgsz: int | None = int(_float("VISION_IMGSZ", 0)) or None
    # Two damages are "the same" when IoU >= this after alignment (match_damages).
    iou_threshold: float = _float("VISION_IOU_THRESHOLD", 0.3)
    # Minimum RANSAC inliers to trust the pickup -> return alignment.
    min_inliers: int = int(_float("VISION_MIN_INLIERS", 25))
    # Car filter: a small COCO model finds the car; damages mostly outside it (asphalt, walls) are
    # dropped and parts are read relative to the car. "yolov8n.pt" is downloaded once by ultralytics.
    car_filter: bool = os.getenv("VISION_CAR_FILTER", "true").lower() == "true"
    car_model: str = os.getenv("VISION_CAR_MODEL", "yolov8n.pt")
    # Keep a damage when at least this share of its box lies on the car.
    car_overlap: float = _float("VISION_CAR_OVERLAP", 0.5)
    # "cpu", "0" (first GPU), ... passed to ultralytics.
    device: str = os.getenv("VISION_DEVICE", "cpu")


settings = Settings()
