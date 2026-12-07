"""Segmentation accuracy (mAP) and CPU speed of a trained model.

From backend/vision:
  python scripts/eval_segmentation.py --weights ../../data/models/damage-seg.pt --data ../../data/yolo/data.yaml --split val
Writes reports/segmentation_<split>.json (git-ignored folder is fine; do not commit data).
Use it to compare models, e.g. YOLOv8n-seg vs YOLOv8s-seg (or a Mask R-CNN run evaluated on the same split).
"""

import argparse
import json
from pathlib import Path

import _common  # noqa: F401


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--weights", required=True)
    ap.add_argument("--data", required=True)
    ap.add_argument("--split", default="val")
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--out", default="reports")
    args = ap.parse_args()

    from ultralytics import YOLO

    model = YOLO(args.weights)
    m = model.val(data=args.data, split=args.split, imgsz=args.imgsz, device=args.device, plots=False, verbose=False)
    names = dict(model.names)
    per_class = {}
    for i, c in enumerate(m.seg.ap_class_index):
        per_class[names[int(c)]] = {"mask_mAP50": round(float(m.seg.ap50[i]), 4), "mask_mAP50_95": round(float(m.seg.ap[i]), 4)}
    report = {
        "weights": args.weights, "split": args.split, "imgsz": args.imgsz, "device": args.device,
        "mask": {"mAP50": round(float(m.seg.map50), 4), "mAP50_95": round(float(m.seg.map), 4),
                 "precision": round(float(m.seg.mp), 4), "recall": round(float(m.seg.mr), 4)},
        "box": {"mAP50": round(float(m.box.map50), 4), "mAP50_95": round(float(m.box.map), 4)},
        "per_class": per_class,
        "speed_ms_per_image": {k: round(float(v), 2) for k, v in m.speed.items()},
    }
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"segmentation_{args.split}.json"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    print("wrote", path)


if __name__ == "__main__":
    main()
