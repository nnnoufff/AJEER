# Vision service — Member 1 (Sulaiman)

Damage segmentation and before/after change detection. Contract: `contracts/ajeer_contracts/vision.py`.

## What is implemented

| File | What it does |
|---|---|
| `app/core/detect.py` | `load_model` (YOLOv8-seg via ultralytics), `segment_damages` (EXIF-rotated photo, capped to 2048 px, class names mapped to `DamageType`, severity from mask area), `map_to_part` (part from where the box sits in the guided framing), `refine_part` (a broken lamp is always on a lamp, broken glass on a window), car filter (`on_car`: drops hits on asphalt or walls) |
| `app/core/compare.py` | `align_images` (ORB + RANSAC homography, sanity-checked), `match_damages` (one-to-one by IoU or containment), `compare_rental` (all 8 views, ids `d-001`…, `photo_before/after` set) |
| `app/core/metrics.py` | New-damage precision / recall and a confidence-threshold sweep |
| `app/main.py` | Loads the model at startup; 503 without weights, 422 bad image, 400 path outside `/data`, 404 missing return photo |
| `scripts/` | `review_eval.py` (evaluate on your photos by reviewing boxes), `prepare_dataset.py`, `train.py`, `eval_segmentation.py`, `eval_change.py`, `predict.py` |
| `tests/test_core.py` | 50+ unit tests (fake colour model + synthetic photos; no weights needed) |

### Safety rules in the comparison (all produce `is_new=None` → `needs_confirmation`, never charged until staff confirm)
- no pickup photo for that view
- pickup and return photos cannot be aligned
- a matched damage grew more than 2× or got a worse severity

A view whose pickup photo had no damage at all marks every return damage as new (no alignment needed).

## Configuration (environment variables)

| Variable | Default | Meaning |
|---|---|---|
| `MOCK` | `true` | `true` returns the fixtures |
| `VISION_MODEL_PATH` | `/data/models/damage-seg.pt` | trained weights |
| `VISION_PHOTO_ROOT` | `/data` | `/compare` only reads files under this folder |
| `VISION_MIN_SCORE` | `0.4` | detections below are dropped (weak hits on clean cars were ~0.29 in tests) |
| `VISION_CLASS_MIN_SCORE` | `broken_glass:0.8,broken_lamp:0.9` | stricter minimum per damage type (reflections on clean glass/lamps were read as broken); empty = off |
| `VISION_IMGSZ` | from the weights | inference size; unset = the size the model was trained at |
| `VISION_IOU_THRESHOLD` | `0.3` | match threshold after alignment |
| `VISION_MIN_INLIERS` | `25` | minimum RANSAC inliers to trust an alignment |
| `VISION_CAR_FILTER` | `true` | find the car first (COCO `yolov8n.pt`, downloaded once, 6 MB); drop damages mostly off the car and read parts relative to the car |
| `VISION_CAR_MODEL` | `yolov8n.pt` | car-finder weights |
| `VISION_CAR_OVERLAP` | `0.5` | keep a damage when at least this share of its box is on the car |
| `VISION_DEVICE` | `cpu` | `cpu` or a GPU index |

## Run and test

```bash
# from the repo root
pip install -e contracts -r backend/vision/requirements.txt
cd backend/vision
MOCK=true pytest -q                                  # CI: test_api (mock) + test_core (real logic)

# real model
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements-model.txt
MOCK=false VISION_MODEL_PATH=../../data/models/damage-seg.pt VISION_PHOTO_ROOT=../../data uvicorn app.main:app --port 8001
curl localhost:8001/health                           # model_loaded must be true
curl -X POST localhost:8001/inspect -F rental_id=R-1 -F view=rear_left -F photo=@some.jpg
curl -X POST localhost:8001/compare -H 'Content-Type: application/json' \
  -d '{"rental_id":"R-1","pickup_photos":{"rear_left":"/abs/data/photos/R-1/pickup/rear_left.jpg"},"return_photos":{"rear_left":"/abs/data/photos/R-1/return/rear_left.jpg"}}'
```

Docker with the real model: `docker compose build --build-arg WITH_MODEL=true vision`, set `VISION_MOCK=false` in `.env`, put the weights at `data/models/damage-seg.pt`.

## Evaluate on your own photos (no labelling tool)

```cmd
python scripts\review_eval.py run   --data C:\AJEER-eval --weights ..\..\data\models\damage-yolov8s.pt
rem open C:\AJEER-eval\eval_out\overlays, fill "truth" in review.csv and "missed" in missed.csv
python scripts\review_eval.py score --data C:\AJEER-eval
```
Photos: `C:\AJEER-eval\pickup\<car>\<view>.jpg` and `C:\AJEER-eval\return\<car>\<view>.jpg`
(view in English or Arabic: `front.jpg`, `خلف يسار.jpg`). `truth`: pickup `damage|false`,
return `new|old|false`. `score` writes `eval_out\report.md` with precision, recall, wrong charges and a
threshold table for the gateway's CONFIDENCE_THRESHOLD.

## Train and evaluate

```bash
cd backend/vision
# 1. COCO segmentation export (CarDD, or our photos labelled in CVAT / Roboflow) -> YOLO dataset
python scripts/prepare_dataset.py --coco ../../data/raw/ours/annotations.json --images ../../data/raw/ours/images \
    --out ../../data/yolo --group-regex '^(CAR-\d+)'        # keeps each car in one split
# 2. train (pretrained yolov8s-seg; use --device 0 on a GPU)
python scripts/train.py --data ../../data/yolo/data.yaml --model yolov8s-seg.pt --epochs 100
cp runs/segment/damage/weights/best.pt ../../data/models/damage-seg.pt
# 3. segmentation mAP + CPU speed  -> reports/segmentation_val.json
python scripts/eval_segmentation.py --weights ../../data/models/damage-seg.pt --data ../../data/yolo/data.yaml
# 4. new-damage precision / recall + threshold sweep -> reports/change_detection.json
python scripts/eval_change.py --pairs ../../data/pairs --weights ../../data/models/damage-seg.pt
# 5. look at one result
python scripts/predict.py --weights ../../data/models/damage-seg.pt --view rear_left --pickup p.jpg --return r.jpg
```

`data/pairs` layout and the ground-truth file format are in the docstring of `scripts/eval_change.py`.
Name photo files with the car id first (`CAR-01_rear_left.jpg`) so `--group-regex` works.

Agree `CONFIDENCE_THRESHOLD` (gateway `lifecycle.py`, Member 4) from the `eval_change.py` sweep: it prints the
lowest threshold with precision ≥ 0.95 for charged damages.

## Frontend (src/inspection/)
- `/pickup/:rentalId` — `PickupCapture.jsx`: guided 8 views → `uploadPhoto` (pickup) + `inspect` → pickup report → "أقر بتقرير الاستلام" → `acknowledgePickup`
- `/return/:rentalId` — `ReturnCompare.jsx`: 8 return photos → `completeReturn` → before/after with boxes, tags جديد / سابق / يحتاج تأكيد / مؤكد / مرفوض, `reviewDamage`, "صورة معدّلة"
- Shared: `CaptureFlow.jsx`, `PhotoOverlay.jsx`, `Blueprint.jsx`, `labels.js`, `device.js`, `shared.jsx`, `inspection.css`
- Photos stored under `/data/photos/...` are shown via `photoSrc()` in `api/vision.js` = `VITE_PHOTO_BASE` (default: gateway URL) + path. The gateway must serve them (open item for Member 4).

## Windows quick start (real model on your machine)

Weights are never committed (`data/` is git-ignored). Put the approved weights at `data\models\damage-seg.pt`.

```cmd
cd C:\mine\backend\vision
pip install -e ..\..\contracts -r requirements.txt
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements-model.txt
set MOCK=true
python -m pytest -q                       & rem expect: all passed
python scripts\predict.py --weights ..\..\data\models\damage-seg.pt --image front.jpg --view front
```

One click: `backend\vision\start_vision.bat` starts the service with `data\models\damage-yolov8s.pt`.

Whole site with the real model (Docker Desktop): `VISION_MOCK=false` in `.env`, `VITE_MOCK=false` in
`frontend\.env`, then from the repo root:
`docker compose build --build-arg WITH_MODEL=true vision` and `docker compose up --build`.
Check `http://localhost:8001/health` shows `"model_loaded": true`.

### Model in use (leader approved, demo only)
Third-party CarDD-trained YOLO weights, approved by the team leader for this project's demo. CarDD
images need a licence for commercial use, so do not ship this model commercially; never commit or
share the weights outside the team. The final model should be fine-tuned on our own photos
(scripts above) and evaluated with `eval_segmentation.py` and `eval_change.py`.

### Open items for other members
- Member 4: `frontend/src/mocks/handlers.js` line 21 should be
  `const withStatus = (body, status) => ({ ...body, status })` — today every mock using it returns an
  empty body, so "أقر بتقرير الاستلام" fails in mock mode (the real gateway is not affected).
- Member 4: the gateway should serve `/data/photos/...` so the return page can show the pickup photo
  next to the return photo (the page uses `VITE_PHOTO_BASE` + path, default the gateway URL).
