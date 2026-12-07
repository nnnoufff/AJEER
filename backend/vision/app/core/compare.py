"""Before/after change detection — Member 1.

For each view: detect damages on the pickup and the return photo, align the two photos
(ORB features + RANSAC homography), bring the return damages into the pickup frame and
match them by overlap. Matched -> is_new=False, unmatched -> is_new=True.

When we cannot tell (no pickup photo, alignment failed, the damage grew or got worse),
is_new=None: the gateway turns that into needs_confirmation, which is never charged
until staff confirm. Output bboxes are always in the *return* photo's pixels.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from ajeer_contracts.common import Severity, View
from ajeer_contracts.vision import Damage

from app.config import settings
from app.core import detect

# Feature matching runs on a copy with this long side (speed); H is scaled back.
_FEATURE_SIDE = 1024
# A matched damage this much bigger at return, or a worse severity, is sent to staff.
GROWTH_RATIO = 2.0
# Small boxes rarely reach a high IoU after alignment: also match when this much of the
# smaller box lies inside the other one.
CONTAINMENT_THRESHOLD = 0.6
_SEV_RANK = {Severity.minor: 0, Severity.medium: 1, Severity.severe: 2}


class AlignmentError(RuntimeError):
    """The two photos could not be aligned (different car, framing too different, blur)."""


class PhotoPathError(ValueError):
    """A photo path outside the shared photo folder."""


# ---------- alignment ----------

def _gray_small(img: np.ndarray) -> tuple[np.ndarray, float]:
    s = min(1.0, _FEATURE_SIDE / max(img.shape[:2]))
    small = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else img
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY) if small.ndim == 3 else small
    return cv2.equalizeHist(gray), s  # equalise: pickup and return light differ


def estimate_homography(src: np.ndarray, dst: np.ndarray, min_inliers: int | None = None) -> np.ndarray | None:
    """3x3 H mapping pixels of `src` onto `dst`, or None when the photos do not align."""
    min_inliers = settings.min_inliers if min_inliers is None else min_inliers
    g1, s1 = _gray_small(src)
    g2, s2 = _gray_small(dst)
    orb = cv2.ORB_create(nfeatures=5000)
    k1, d1 = orb.detectAndCompute(g1, None)
    k2, d2 = orb.detectAndCompute(g2, None)
    if d1 is None or d2 is None or len(k1) < min_inliers or len(k2) < min_inliers:
        return None
    pairs = cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(d1, d2, k=2)
    good = [p[0] for p in pairs if len(p) == 2 and p[0].distance < 0.75 * p[1].distance]
    if len(good) < min_inliers:
        return None
    a = np.float32([k1[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
    b = np.float32([k2[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
    H, mask = cv2.findHomography(a, b, cv2.RANSAC, 5.0)
    if H is None or mask is None or int(mask.sum()) < min_inliers:
        return None
    # Back to full-resolution pixels: H_full = S2^-1 . H . S1
    H = np.diag([1 / s2, 1 / s2, 1.0]) @ H @ np.diag([s1, s1, 1.0])
    return H if _plausible(H, src.shape[1], src.shape[0]) else None


def _plausible(H: np.ndarray, w: int, h: int) -> bool:
    """Reject degenerate warps (flips, collapses, huge zoom)."""
    corners = np.float32([[0, 0], [w, 0], [w, h], [0, h]]).reshape(-1, 1, 2)
    try:
        q = cv2.perspectiveTransform(corners, H).reshape(-1, 2)
    except cv2.error:
        return False
    if not np.all(np.isfinite(q)) or not cv2.isContourConvex(q.astype(np.float32)):
        return False
    ratio = cv2.contourArea(q.astype(np.float32)) / float(w * h)
    return 0.25 <= ratio <= 4.0


def align_images(pickup_image: bytes, return_image: bytes) -> bytes:
    """Align the return photo to the pickup photo (feature matching + homography).

    Returns the return photo warped into the pickup photo's frame, as JPEG bytes.
    Raises AlignmentError when the photos cannot be aligned.
    """
    pickup = detect.decode_image(pickup_image)
    ret = detect.decode_image(return_image)
    H = estimate_homography(ret, pickup)
    if H is None:
        raise AlignmentError("could not align the return photo to the pickup photo")
    warped = cv2.warpPerspective(ret, H, (pickup.shape[1], pickup.shape[0]))
    ok, buf = cv2.imencode(".jpg", warped, [cv2.IMWRITE_JPEG_QUALITY, 92])
    if not ok:
        raise AlignmentError("could not encode the aligned image")
    return buf.tobytes()


def transform_bbox(bbox: list[int], H: np.ndarray) -> list[int]:
    x1, y1, x2, y2 = bbox
    pts = np.float32([[x1, y1], [x2, y1], [x2, y2], [x1, y2]]).reshape(-1, 1, 2)
    q = cv2.perspectiveTransform(pts, H).reshape(-1, 2)
    return [int(round(q[:, 0].min())), int(round(q[:, 1].min())), int(round(q[:, 0].max())), int(round(q[:, 1].max()))]


# ---------- matching ----------

def _area(b: list[int]) -> float:
    return max(0, b[2] - b[0]) * max(0, b[3] - b[1])


def _inter(a: list[int], b: list[int]) -> float:
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return float(max(0, w) * max(0, h))


def iou(a: list[int], b: list[int]) -> float:
    i = _inter(a, b)
    u = _area(a) + _area(b) - i
    return i / u if u > 0 else 0.0


def containment(a: list[int], b: list[int]) -> float:
    m = min(_area(a), _area(b))
    return _inter(a, b) / m if m > 0 else 0.0


def match_damages(before: list[Damage], after: list[Damage], iou_threshold: float = 0.3) -> list[Damage]:
    """Mark each damage in `after` as is_new=True/False by matching it to `before`.

    Both lists must be in the same pixel frame (align first). One-to-one greedy matching
    by IoU (or containment for small boxes), any damage type: the classifier may call the
    same mark a scratch at pickup and paint damage at return.
    A match that grew more than GROWTH_RATIO or got a worse severity -> is_new=None (staff).
    """
    candidates = []
    for j, a in enumerate(after):
        for i, b in enumerate(before):
            ov, ct = iou(a.bbox, b.bbox), containment(a.bbox, b.bbox)
            if ov >= iou_threshold or ct >= CONTAINMENT_THRESHOLD:
                candidates.append((ov, ct, j, i))
    candidates.sort(reverse=True)
    match: dict[int, int] = {}
    used: set[int] = set()
    for _, _, j, i in candidates:
        if j not in match and i not in used:
            match[j] = i
            used.add(i)

    out = []
    for j, a in enumerate(after):
        if j not in match:
            out.append(a.model_copy(update={"is_new": True}))
            continue
        b = before[match[j]]
        worse = _SEV_RANK[a.severity] > _SEV_RANK[b.severity]
        grew = _area(b.bbox) > 0 and _area(a.bbox) / _area(b.bbox) > GROWTH_RATIO
        out.append(a.model_copy(update={"is_new": None if (worse or grew) else False}))
    return out


# ---------- one view, whole rental ----------

def resolve_photo_path(path: str) -> Path:
    """Only read files inside the shared photo folder (paths come from the gateway)."""
    root = Path(settings.photo_root).resolve()
    p = Path(path).resolve()
    if p != root and root not in p.parents:
        raise PhotoPathError(f"photo path outside {root}: {path}")
    return p


def _detect(image: np.ndarray, scale: float, view: View) -> list[Damage]:
    return detect.detect_image(image, scale, view)


def compare_view(view: View, pickup_bytes: bytes | None, return_bytes: bytes) -> list[Damage]:
    """Damages on the return photo of one view, with is_new set (bboxes in return pixels)."""
    ret_img, ret_scale = detect.decode_image_with_scale(return_bytes)
    after = _detect(ret_img, ret_scale, view)
    if not after:
        return []
    if pickup_bytes is None:  # no pickup photo for this view: we cannot tell
        return [d.model_copy(update={"is_new": None}) for d in after]

    pick_img, pick_scale = detect.decode_image_with_scale(pickup_bytes)
    before = _detect(pick_img, pick_scale, view)
    if not before:  # car was clean in this view at pickup: everything here is new
        return [d.model_copy(update={"is_new": True}) for d in after]

    H = estimate_homography(ret_img, pick_img)
    if H is None:  # photos do not align: send everything in this view to staff
        return [d.model_copy(update={"is_new": None}) for d in after]

    # Return original pixels -> pickup original pixels: S_p^-1 . H . S_r  (S = decode scale)
    H_orig = np.diag([1 / pick_scale, 1 / pick_scale, 1.0]) @ H @ np.diag([ret_scale, ret_scale, 1.0])
    after_in_pickup = [d.model_copy(update={"bbox": transform_bbox(d.bbox, H_orig)}) for d in after]
    matched = match_damages(before, after_in_pickup, settings.iou_threshold)
    return [a.model_copy(update={"is_new": m.is_new}) for a, m in zip(after, matched)]


def compare_rental(pickup_photos: dict[View, str], return_photos: dict[View, str]) -> list[Damage]:
    """Full comparison for one rental across all 8 views.

    Views without a return photo are skipped. Damage ids are d-001, d-002, ... in view order.
    """
    pickup = {View(k): v for k, v in pickup_photos.items()}
    ret = {View(k): v for k, v in return_photos.items()}
    damages: list[Damage] = []
    for view in View:  # stable order: front, rear, right, left, front_right, ...
        if view not in ret:
            continue
        ret_path = resolve_photo_path(ret[view])
        pick_path = resolve_photo_path(pickup[view]) if view in pickup else None
        pick_bytes = pick_path.read_bytes() if pick_path and pick_path.is_file() else None
        for d in compare_view(view, pick_bytes, ret_path.read_bytes()):
            damages.append(
                d.model_copy(update={
                    "damage_id": f"d-{len(damages) + 1:03d}",
                    "photo_before": pickup.get(view),
                    "photo_after": ret[view],
                })
            )
    return damages
