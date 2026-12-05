# Member 1 — Vision

Read first: [CONTRIBUTING.md](CONTRIBUTING.md)

## You own
- `backend/vision/`
- `frontend/src/inspection/`, `frontend/src/api/vision.js`

## Do not edit
- `main` directly
- Any file outside the list above (except UI edits — see CONTRIBUTING.md)
- `contracts/ajeer_contracts/` without approval from all members (see CONTRIBUTING.md §3)

## API (routes already wired in `app/main.py`)
| Endpoint | Request | Response | Called by |
|---|---|---|---|
| `POST /inspect` | multipart: `rental_id`, `view`, `photo` | `InspectResponse` | Gateway agent (`inspect_damage`), pickup page |
| `POST /compare` | `CompareRequest` | `CompareResponse` | Gateway only (`POST /rentals/{id}/return` builds the claim from it) |

Models: `contracts/ajeer_contracts/vision.py`. Photos are saved by the gateway under `/data/photos/<rental_id>/<stage>/<view>.jpg`; `/compare` receives those paths and reads the files directly.

How your output is used: the gateway turns each `Damage` into a `DamageStatus` (`backend/gateway/app/lifecycle.py`):
`is_new=False` → `pre_existing` · `is_new=True` and `confidence >= 0.75` → `new` · lower confidence or `is_new=None` → `needs_confirmation` (never charged until staff confirm).
The 0.75 threshold is a placeholder: set it with Member 4 from your precision/recall results.

## Functions to implement
| File | Function | Returns |
|---|---|---|
| `app/core/detect.py` | `load_model(model_path)` | model |
| | `segment_damages(image_bytes, view)` | `list[Damage]` (`is_new=None`) |
| | `map_to_part(bbox, view)` | part name, e.g. `rear_door_left` |
| `app/core/compare.py` | `align_images(pickup_image, return_image)` | aligned image |
| | `match_damages(before, after, iou_threshold)` | `list[Damage]` with `is_new` set |
| | `compare_rental(pickup_photos, return_photos)` | `list[Damage]` for all 8 views |

## Research before building
- [ ] Datasets: CarDD, Roboflow car-damage sets — check each license allows this use; note class names and how they map to `DamageType`
- [ ] Visit or ask one rental branch: where cars are inspected, lighting, how staff photograph today
- [ ] Which damages offices actually charge for vs ignore (smallest scratch they care about) → sets the detection threshold
- [ ] Compare YOLOv8-seg vs Mask R-CNN on your data: accuracy, speed on CPU

## Tasks
- [ ] Photograph 15–20 cars twice (pickup and return, 8 views each), label them
- [ ] Train and evaluate segmentation (mAP)
- [ ] Change detection + new-damage precision / recall
- [ ] Unit tests for your `app/core/` functions in `tests/test_core.py`; `tests/test_api.py` must keep passing
- [ ] Agree the confidence threshold for `needs_confirmation` with Member 4 (`CONFIDENCE_THRESHOLD` in `backend/gateway/app/lifecycle.py`)
- [ ] React: guided 8-view pickup capture (`PickupCapture.jsx`): `uploadPhoto` (stage `pickup`) + `inspect` per view → pickup report (pre-existing damages) → renter taps "أقر بتقرير الاستلام" → `acknowledgePickup()` (rental `contracted` → `active`)
- [ ] React: return comparison (`ReturnCompare.jsx`): `uploadPhoto` (stage `return`) for 8 views → `completeReturn()` returns the `Claim` → before/after with overlay; tag each damage `جديد` / `سابق` / `يحتاج تأكيد`; staff confirm or reject `needs_confirmation` with `reviewDamage()`; show "صورة معدّلة" when `photo_status` is `tampered` (excluded from charging)
- Design reference: `/reference/inspection` (`frontend/src/app/reference/Inspection.jsx`)
- [ ] Nice to have: VLM plain-language damage explanation
