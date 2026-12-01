# Member 1 — Vision

Read first: [CONTRIBUTING.md](CONTRIBUTING.md)

## You own
- `services/vision/`
- `frontend/src/inspection/`

## Do not edit
- `main` directly
- Any folder outside the two above (except UI edits — see CONTRIBUTING.md)
- `contracts/` without approval from all members

## API
| Endpoint | Input | Output |
|---|---|---|
| `POST /inspect` | One car photo + view name | List of damages (part, type, severity, bbox, confidence) |
| `POST /compare` | Pickup photo set + return photo set | Damages marked `is_new: true/false` |

## Tasks
- [ ] `MOCK=true` mode returning `contracts/fixtures/vision/*.json`
- [ ] Dataset: check CarDD / Roboflow license, prepare training split
- [ ] Photograph 15–20 cars twice (pickup and return, 8 views each)
- [ ] Damage segmentation model (YOLOv8-seg or Mask R-CNN)
- [ ] Change detection: match pickup vs return damages per view
- [ ] Evaluation: mAP, new-damage precision and recall
- [ ] Dockerfile for the service
- [ ] React: guided 8-view pickup capture page
- [ ] React: before/after comparison page with damage overlay
- [ ] Nice to have: VLM plain-language damage explanation
