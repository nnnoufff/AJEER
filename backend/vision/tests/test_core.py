"""Unit tests for app/core (Member 1). No model weights needed: a colour-based fake model
stands in for YOLO (red mark = scratch, blue mark = dent), so alignment, matching and the
full /compare flow run on real (synthetic) photos."""

import io

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from ajeer_contracts.common import DamageType, Severity, View
from ajeer_contracts.vision import CompareResponse, Damage, InspectResponse
from app.config import settings
from app.core import compare, detect, metrics
from app.core.detect import RawDetection

W, H = 960, 720


# ---------- helpers ----------

def textured(seed: int = 0) -> np.ndarray:
    """A grey image full of corners/edges so ORB has features (stands in for a car photo)."""
    rng = np.random.default_rng(seed)
    img = np.full((H, W), 128, np.uint8)
    for _ in range(260):
        x, y = int(rng.integers(0, W)), int(rng.integers(0, H))
        s = int(rng.integers(8, 60))
        c = int(rng.integers(0, 255))
        if rng.random() < 0.5:
            cv2.rectangle(img, (x, y), (x + s, y + s // 2), c, -1)
        else:
            cv2.circle(img, (x, y), s // 2, c, -1)
    return cv2.cvtColor(cv2.GaussianBlur(img, (3, 3), 0), cv2.COLOR_GRAY2BGR)


def mark(img: np.ndarray, box: list[int], color: str) -> np.ndarray:
    out = img.copy()
    bgr = (0, 0, 255) if color == "red" else (255, 0, 0)
    cv2.rectangle(out, (box[0], box[1]), (box[2], box[3]), bgr, -1)
    return out


def jpeg(img: np.ndarray) -> bytes:
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 95])
    assert ok
    return buf.tobytes()


TRUE_H = np.array([[0.97, 0.03, 18.0], [-0.02, 0.99, -12.0], [1.5e-5, -1e-5, 1.0]])


class ColourModel:
    """Finds saturated red (scratch) and blue (dent) blobs."""

    def predict(self, image_bgr):
        out = []
        for lo, hi, label, score in [((0, 0, 150), (90, 90, 255), "scratch", 0.92), ((150, 0, 0), (255, 90, 90), "dent", 0.88)]:
            m = cv2.inRange(image_bgr, np.array(lo), np.array(hi))
            n, _, stats, _ = cv2.connectedComponentsWithStats(m)
            for i in range(1, n):
                x, y, w, h, a = stats[i]
                if a > 40:
                    out.append(RawDetection(label, score, [int(x), int(y), int(x + w), int(y + h)], float(a)))
        return out


@pytest.fixture(autouse=True)
def no_car_filter():
    """Tests never download yolov8n.pt; car-filter tests install a fake locator."""
    detect.set_car_locator(False)
    yield
    detect.set_car_locator(None)


class FixedCar:
    def __init__(self, box):
        self.box = box

    def locate(self, image_bgr):
        return self.box


@pytest.fixture
def fake_model():
    detect.set_model(ColourModel())
    yield
    detect.set_model(None)


def dmg(box, sev=Severity.minor, t=DamageType.scratch, conf=0.9, did="x"):
    return Damage(damage_id=did, view=View.left, part="p", type=t, severity=sev, bbox=box, confidence=conf)


# ---------- detect.py ----------

@pytest.mark.parametrize("label,expected", [
    ("scratch", DamageType.scratch), ("Dents", DamageType.dent), ("glass shatter", DamageType.broken_glass),
    ("lamp_broken", DamageType.broken_lamp), ("paint-damage", DamageType.paint_damage), ("crack", DamageType.crack),
    ("broken_glass", DamageType.broken_glass), ("tire flat", None), ("door", None),
])
def test_to_damage_type(label, expected):
    assert detect.to_damage_type(label) is expected


def test_severity():
    assert detect.severity_for(DamageType.scratch, 0.001) is Severity.minor
    assert detect.severity_for(DamageType.scratch, 0.02) is Severity.medium
    assert detect.severity_for(DamageType.dent, 0.05) is Severity.severe
    assert detect.severity_for(DamageType.broken_lamp, 0.001) is Severity.medium  # never minor


@pytest.mark.parametrize("bbox,view,part", [
    ([50, 400, 100, 500], View.left, "front_bumper_left"),  # image left = car front on the left side
    ([1180, 400, 1230, 500], View.left, "rear_bumper_left"),
    ([500, 450, 600, 550], View.left, "front_door_left"),
    ([700, 450, 800, 550], View.left, "rear_door_left"),
    ([500, 100, 600, 200], View.left, "front_window_left"),
    ([250, 850, 330, 950], View.left, "front_wheel_left"),
    ([1180, 400, 1230, 500], View.right, "front_bumper_right"),  # mirrored
    ([700, 450, 800, 550], View.right, "front_door_right"),
    ([600, 100, 700, 200], View.front, "windshield"),
    ([600, 400, 700, 500], View.front, "hood"),
    ([100, 400, 200, 500], View.front, "headlight_right"),  # car's right is on the image left
    ([600, 800, 700, 900], View.front, "front_bumper"),
    ([100, 800, 200, 900], View.rear, "rear_bumper_left"),
    ([1100, 400, 1200, 500], View.rear, "taillight_right"),
    ([100, 800, 200, 900], View.front_left, "front_bumper_left"),
    ([1000, 500, 1100, 600], View.front_left, "front_fender_left"),
    ([1000, 800, 1100, 900], View.front_right, "front_bumper_right"),
    ([100, 500, 200, 600], View.rear_left, "rear_quarter_panel_left"),
    ([1000, 800, 1100, 900], View.rear_left, "rear_bumper_left"),
    ([100, 800, 200, 900], View.rear_right, "rear_bumper_right"),
])
def test_map_to_part(bbox, view, part):
    assert detect.map_to_part(bbox, view, (1280, 960)) == part


def test_map_to_part_uses_image_size():
    # Same relative position, different photo size -> same part.
    assert detect.map_to_part([25, 200, 50, 250], View.left, (640, 480)) == "front_bumper_left"
    assert detect.map_to_part([50, 400, 100, 500], "left") == "front_bumper_left"  # default 1280x960


@pytest.mark.parametrize("part,dtype,view,expected", [
    ("hood", DamageType.broken_lamp, View.front, "headlight"),
    ("front_bumper_right", DamageType.broken_lamp, View.front, "headlight_right"),
    ("trunk", DamageType.broken_lamp, View.rear, "taillight"),
    ("rear_quarter_panel_left", DamageType.broken_lamp, View.rear_left, "taillight_left"),
    ("headlight_left", DamageType.broken_lamp, View.front, "headlight_left"),  # already a lamp
    ("hood", DamageType.broken_glass, View.front, "windshield"),
    ("trunk", DamageType.broken_glass, View.rear, "rear_window"),
    ("front_door_left", DamageType.broken_glass, View.left, "front_window_left"),
    ("rear_door_right", DamageType.broken_glass, View.right, "rear_window_right"),
    ("hood", DamageType.dent, View.front, "hood"),  # other types keep the position-based part
])
def test_refine_part(part, dtype, view, expected):
    assert detect.refine_part(part, dtype, view) == expected


def test_detections_to_damages_filters_and_clamps(monkeypatch):
    monkeypatch.setattr(settings, "class_min_score", {})  # this test is about clamping, not per-type minimums
    raw = [
        RawDetection("dent", 0.9, [-10, 10, 200, 120], 3000.0),
        RawDetection("tire flat", 0.99, [0, 0, 50, 50]),  # not a DamageType: dropped
        RawDetection("scratch", 0.1, [0, 0, 50, 50]),  # below min score: dropped
        RawDetection("scratch", 0.95, [300, 300, 301, 400]),  # 1px wide: dropped
        RawDetection("lamp broken", 0.6, [500, 200, 400, 300]),  # flipped coords: sorted
    ]
    out = detect.detections_to_damages(raw, View.front, (640, 480))
    assert [d.type for d in out] == [DamageType.dent, DamageType.broken_lamp]
    assert out[0].bbox == [0, 10, 200, 120] and out[1].bbox == [400, 200, 500, 300]
    assert all(d.is_new is None for d in out)
    assert [d.damage_id for d in out] == ["front-01", "front-02"]


def test_detections_scale_back_to_original_pixels():
    out = detect.detections_to_damages([RawDetection("dent", 0.9, [100, 100, 200, 200])], View.rear, (1000, 500), scale=0.5)
    assert out[0].bbox == [200, 200, 400, 400]


def test_decode_applies_exif_rotation_and_cap():
    img = Image.new("RGB", (300, 100), "white")
    exif = img.getexif()
    exif[0x0112] = 6  # rotate 90 CW when displayed
    buf = io.BytesIO()
    img.save(buf, "JPEG", exif=exif)
    arr = detect.decode_image(buf.getvalue())
    assert arr.shape[:2] == (300, 100)  # (h, w): portrait, like the browser shows it

    big = io.BytesIO()
    Image.new("RGB", (4096, 2048)).save(big, "JPEG")
    arr, scale = detect.decode_image_with_scale(big.getvalue())
    assert max(arr.shape[:2]) == detect.MAX_SIDE and scale == 0.5


def test_decode_rejects_garbage():
    with pytest.raises(detect.BadImage):
        detect.decode_image(b"not an image")


def test_segment_damages(fake_model):
    photo = mark(textured(), [400, 300, 470, 330], "red")
    out = detect.segment_damages(jpeg(photo), View.left)
    assert len(out) == 1
    d = out[0]
    assert d.type is DamageType.scratch and d.is_new is None and d.view is View.left
    assert abs(d.bbox[0] - 400) <= 3 and abs(d.bbox[3] - 330) <= 3
    assert d.part == detect.map_to_part(d.bbox, View.left, (W, H))


# ---------- car filter ----------

def test_on_car_drops_detections_off_the_car():
    car = [100, 100, 500, 400]
    raw = [
        RawDetection("scratch", 0.9, [200, 200, 260, 240]),  # on the car
        RawDetection("broken glass", 0.9, [120, 420, 480, 600]),  # asphalt under the car
        RawDetection("dent", 0.9, [480, 300, 540, 340]),  # half on the edge (with margin) -> kept
    ]
    kept = detect.on_car(raw, car)
    assert [d.label for d in kept] == ["scratch", "dent"]
    assert detect.on_car(raw, None) == raw  # no car found: keep everything


def test_part_is_read_relative_to_the_car():
    # Car fills only the right half of the photo; damage at the car's front end (rear view: car's left).
    raw = [RawDetection("dent", 0.9, [660, 400, 700, 440])]
    car = [640, 300, 1280, 600]
    no_car = detect.detections_to_damages(raw, View.rear, (1280, 960))
    with_car = detect.detections_to_damages(raw, View.rear, (1280, 960), car_box=car)
    assert no_car[0].part == "trunk"  # read against the whole photo: looks central
    assert with_car[0].part == "taillight_left"  # read against the car: its left end


def test_segment_damages_with_car_filter(fake_model):
    photo = mark(mark(textured(), [400, 300, 470, 330], "red"), [100, 650, 200, 700], "blue")
    detect.set_car_locator(FixedCar([300, 200, 800, 600]))
    out = detect.segment_damages(jpeg(photo), View.left)
    assert [d.type for d in out] == [DamageType.scratch]  # the blue mark off the car is gone


def test_car_filter_can_be_turned_off(monkeypatch):
    monkeypatch.setattr(settings, "car_filter", False)
    detect.set_car_locator(None)
    assert detect.get_car_locator() is None


def test_load_model_missing_file(tmp_path):
    with pytest.raises(detect.ModelNotLoaded):
        detect.load_model(str(tmp_path / "nope.pt"))


# ---------- compare.py: alignment ----------

def test_estimate_homography_recovers_warp():
    src = textured(1)
    dst = cv2.warpPerspective(src, TRUE_H, (W, H))
    Hest = compare.estimate_homography(src, dst)
    assert Hest is not None
    pts = np.float32([[100, 100], [800, 120], [500, 600]]).reshape(-1, 1, 2)
    err = np.abs(cv2.perspectiveTransform(pts, Hest) - cv2.perspectiveTransform(pts, TRUE_H)).max()
    assert err < 3.0


def test_estimate_homography_fails_on_unrelated_or_blank():
    assert compare.estimate_homography(textured(1), textured(2)) is None
    blank = np.full((H, W, 3), 128, np.uint8)
    assert compare.estimate_homography(blank, blank) is None


def test_align_images():
    pickup = textured(3)
    ret = cv2.warpPerspective(pickup, TRUE_H, (W, H))
    aligned = cv2.imdecode(np.frombuffer(compare.align_images(jpeg(pickup), jpeg(ret)), np.uint8), cv2.IMREAD_COLOR)
    assert aligned.shape == pickup.shape
    # The centre of the aligned return photo should look like the pickup photo again.
    c = (slice(200, 500), slice(250, 700))
    assert np.abs(aligned[c].astype(int) - pickup[c].astype(int)).mean() < 12
    with pytest.raises(compare.AlignmentError):
        compare.align_images(jpeg(pickup), jpeg(textured(9)))


def test_transform_bbox_identity():
    assert compare.transform_bbox([10, 20, 30, 40], np.eye(3)) == [10, 20, 30, 40]


# ---------- compare.py: matching ----------

def test_match_damages_basic():
    before = [dmg([100, 100, 200, 150])]
    after = [dmg([105, 102, 205, 152]), dmg([400, 400, 450, 430])]
    out = compare.match_damages(before, after)
    assert [d.is_new for d in out] == [False, True]
    assert after[0].is_new is None  # inputs untouched


def test_match_damages_one_to_one():
    before = [dmg([100, 100, 200, 150])]
    after = [dmg([100, 100, 200, 150]), dmg([102, 101, 198, 149])]
    assert sorted(str(d.is_new) for d in compare.match_damages(before, after)) == ["False", "True"]


def test_match_damages_small_box_containment():
    before = [dmg([100, 100, 300, 200])]  # pickup saw a larger area
    after = [dmg([150, 130, 180, 150])]  # tiny box inside: IoU low, containment 1.0
    assert compare.match_damages(before, after)[0].is_new is False


def test_match_damages_grown_or_worse_goes_to_staff():
    before = [dmg([100, 100, 150, 150])]
    grown = [dmg([90, 90, 200, 200])]
    worse = [dmg([100, 100, 150, 150], sev=Severity.severe)]
    assert compare.match_damages(before, grown)[0].is_new is None
    assert compare.match_damages(before, worse)[0].is_new is None


def test_match_damages_empty():
    assert compare.match_damages([], []) == []
    assert compare.match_damages([], [dmg([0, 0, 10, 10])])[0].is_new is True


# ---------- compare.py: whole rental ----------

@pytest.fixture
def photo_root(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "photo_root", str(tmp_path))
    return tmp_path


def save(root, stage, view, img):
    p = root / "photos" / "R-1" / stage / f"{view}.jpg"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(jpeg(img))
    return str(p)


OLD = [200, 250, 260, 275]  # scratch already there at pickup (red)
NEW = [600, 420, 680, 480]  # dent that appears at return (blue)


def test_compare_rental_new_vs_pre_existing(fake_model, photo_root):
    base = textured(5)
    pickup = mark(base, OLD, "red")
    ret = mark(cv2.warpPerspective(pickup, TRUE_H, (W, H)), NEW, "blue")  # moved camera + new dent
    pp, rp = save(photo_root, "pickup", "rear_left", pickup), save(photo_root, "return", "rear_left", ret)

    out = compare.compare_rental({View.rear_left: pp}, {View.rear_left: rp})
    by_type = {d.type: d for d in out}
    assert set(by_type) == {DamageType.scratch, DamageType.dent}
    assert by_type[DamageType.scratch].is_new is False
    assert by_type[DamageType.dent].is_new is True
    assert abs(by_type[DamageType.dent].bbox[0] - NEW[0]) <= 3  # bbox in return pixels
    assert [d.damage_id for d in out] == ["d-001", "d-002"]
    assert all(d.photo_before == pp and d.photo_after == rp for d in out)


def test_compare_rental_missing_pickup_or_clean_or_unaligned(fake_model, photo_root):
    ret_front = mark(textured(6), NEW, "blue")
    clean_rear = textured(7)
    ret_rear = mark(cv2.warpPerspective(clean_rear, TRUE_H, (W, H)), NEW, "blue")
    other_car = mark(textured(8), OLD, "red")  # pickup photo of a different scene
    ret_left = mark(textured(10), OLD, "red")

    ret = {
        View.front: save(photo_root, "return", "front", ret_front),
        View.rear: save(photo_root, "return", "rear", ret_rear),
        View.left: save(photo_root, "return", "left", ret_left),
    }
    pickup = {View.rear: save(photo_root, "pickup", "rear", clean_rear), View.left: save(photo_root, "pickup", "left", other_car)}
    out = {d.view: d for d in compare.compare_rental(pickup, ret)}
    assert out[View.front].is_new is None  # no pickup photo -> staff
    assert out[View.front].photo_before is None
    assert out[View.rear].is_new is True  # clean at pickup -> new
    assert out[View.left].is_new is None  # photos do not align -> staff


def test_compare_rental_rejects_paths_outside_root(fake_model, photo_root):
    with pytest.raises(compare.PhotoPathError):
        compare.compare_rental({}, {View.front: "/etc/passwd"})
    with pytest.raises(compare.PhotoPathError):
        compare.compare_rental({}, {View.front: str(photo_root / ".." / "x.jpg")})


# ---------- API with MOCK=false ----------

@pytest.fixture
def live(monkeypatch, fake_model, photo_root):
    monkeypatch.setattr(settings, "mock", False)
    from app.main import app
    return TestClient(app)


def test_api_inspect_live(live):
    photo = jpeg(mark(textured(), [400, 300, 470, 330], "red"))
    r = live.post("/inspect", data={"rental_id": "R-1", "view": "rear_left"}, files={"photo": ("a.jpg", photo, "image/jpeg")})
    assert r.status_code == 200, r.text
    body = InspectResponse.model_validate(r.json())
    assert body.rental_id == "R-1" and len(body.damages) == 1 and body.damages[0].is_new is None


def test_api_inspect_bad_image(live):
    r = live.post("/inspect", data={"rental_id": "R-1", "view": "front"}, files={"photo": ("a.jpg", b"xx", "image/jpeg")})
    assert r.status_code == 422


def test_api_compare_live(live, photo_root):
    pickup = mark(textured(5), OLD, "red")
    ret = mark(cv2.warpPerspective(pickup, TRUE_H, (W, H)), NEW, "blue")
    body = {"rental_id": "R-1", "pickup_photos": {"rear_left": save(photo_root, "pickup", "rear_left", pickup)},
            "return_photos": {"rear_left": save(photo_root, "return", "rear_left", ret)}}
    r = live.post("/compare", json=body)
    assert r.status_code == 200, r.text
    res = CompareResponse.model_validate(r.json())
    assert sorted(str(d.is_new) for d in res.damages) == ["False", "True"]


def test_api_compare_errors(live, photo_root):
    assert live.post("/compare", json={"rental_id": "R", "pickup_photos": {}, "return_photos": {"front": "/etc/passwd"}}).status_code == 400
    missing = str(photo_root / "photos" / "R" / "return" / "front.jpg")
    assert live.post("/compare", json={"rental_id": "R", "pickup_photos": {}, "return_photos": {"front": missing}}).status_code == 404


def test_api_no_model_returns_503(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "mock", False)
    monkeypatch.setattr(settings, "model_path", str(tmp_path / "missing.pt"))
    detect.set_model(None)
    from app.main import app
    c = TestClient(app)
    r = c.post("/inspect", data={"rental_id": "R-1", "view": "front"}, files={"photo": ("a.jpg", jpeg(textured()), "image/jpeg")})
    assert r.status_code == 503
    assert c.get("/health").json()["model_loaded"] is False


# ---------- metrics.py ----------

def test_metrics_evaluate_and_sweep():
    gt = [[100, 100, 200, 200]]
    cases = [
        metrics.Case(preds=[metrics.Pred([102, 98, 198, 205], True, 0.9), metrics.Pred([400, 400, 450, 450], True, 0.6)], gt_new=gt, name="a"),
        metrics.Case(preds=[metrics.Pred([10, 10, 50, 50], None, 0.95)], gt_new=[[10, 10, 50, 50]], name="b"),
        metrics.Case(preds=[metrics.Pred([0, 0, 9, 9], False, 0.99)], gt_new=[], name="c"),
    ]
    r = metrics.evaluate(cases, threshold=0.5)
    assert (r.tp, r.fp, r.fn, r.gt, r.review) == (1, 1, 1, 2, 1)
    assert r.precision == 0.5 and r.recall == 0.5 and r.recall_with_review == 1.0 and r.wrong == ["a"]

    r75 = metrics.evaluate(cases, threshold=0.75)
    assert (r75.tp, r75.fp, r75.review) == (1, 0, 2) and r75.precision == 1.0
    best = metrics.suggest_threshold(metrics.sweep(cases, [0.5, 0.75, 0.9]), min_precision=0.95)
    assert best.threshold == 0.75


def test_review_scores():
    R = metrics.ReviewRow
    pick = [R(0.9, "damage"), R(0.8, "false"), R(0.5, "damage"), R(0.45, "false")]
    s = metrics.score_pickup(pick, missed=1, threshold=0.4)
    assert (s["tp"], s["false_alarms"], s["real_damages"]) == (2, 2, 3)
    assert s["precision"] == 0.5 and s["recall"] == 0.6667
    s = metrics.score_pickup(pick, missed=1, threshold=0.85)
    assert (s["tp"], s["false_alarms"], s["precision"]) == (1, 0, 1.0)

    ret = [R(0.9, "new", True), R(0.8, "false", True), R(0.6, "new", True), R(0.7, "old", None), R(0.9, "new", False)]
    r = metrics.score_return(ret, missed_new=1, threshold=0.75)
    assert (r["charged"], r["charged_correct"], r["wrongly_charged"], r["to_staff"]) == (2, 1, 1, 2)
    assert r["really_new"] == 4 and r["new_recall_with_staff"] == 0.5 and r["new_called_old"] == 1
    assert metrics.score_return([], 0, 0.75)["charge_precision"] is None


def test_per_type_minimum_score(monkeypatch):
    raw = [RawDetection("glass shatter", 0.73, [10, 10, 100, 60]), RawDetection("glass shatter", 0.93, [200, 10, 300, 60]),
           RawDetection("lamp broken", 0.86, [10, 200, 80, 260]), RawDetection("dent", 0.5, [300, 300, 360, 340])]
    monkeypatch.setattr(settings, "class_min_score", {"broken_glass": 0.8, "broken_lamp": 0.9})
    out = detect.detections_to_damages(raw, View.front, (640, 480))
    assert sorted((d.type.value, d.confidence) for d in out) == [("broken_glass", 0.93), ("dent", 0.5)]
    monkeypatch.setattr(settings, "class_min_score", {})
    assert len(detect.detections_to_damages(raw, View.front, (640, 480))) == 4


def test_class_scores_parsing():
    from app.config import _class_scores
    assert _class_scores("broken_glass:0.8, broken_lamp:0.9") == {"broken_glass": 0.8, "broken_lamp": 0.9}
    assert _class_scores("") == {} and _class_scores("broken_glass:x,dent:0.5") == {"dent": 0.5}
