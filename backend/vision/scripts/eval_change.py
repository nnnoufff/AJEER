"""New-damage precision / recall of the full before/after pipeline, and a threshold sweep
to agree CONFIDENCE_THRESHOLD with Member 4.

Data layout (your 15-20 cars, photographed twice):
  <pairs>/<car_id>/pickup/<view>.jpg
  <pairs>/<car_id>/return/<view>.jpg          view = front, rear, left, right, front_left, ...
  <pairs>/new_damages.json                    ground truth: damages that are really NEW at return
      {"CAR-01": {"rear_left": [[x1, y1, x2, y2], ...], "front": []}, "CAR-02": {}}
      Boxes in pixels of the return photo as it displays (EXIF-rotated). A view missing from the
      file means "no new damage". Every car folder must appear in the file (even as {}).

From backend/vision:
  python scripts/eval_change.py --pairs ../../data/pairs --weights ../../data/models/damage-seg.pt
Writes reports/change_detection.json.
"""

import argparse
import json
from pathlib import Path

import _common  # noqa: F401

from ajeer_contracts.common import View
from app.core import compare, detect, metrics


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pairs", required=True)
    ap.add_argument("--weights", required=True)
    ap.add_argument("--iou", type=float, default=0.3, help="IoU to count a predicted new damage as correct")
    ap.add_argument("--min-precision", type=float, default=0.95, help="target precision for charged damages")
    ap.add_argument("--out", default="reports")
    args = ap.parse_args()

    detect.set_model(detect.load_model(args.weights))
    root = Path(args.pairs)
    gt = json.loads((root / "new_damages.json").read_text(encoding="utf-8"))

    cases, details = [], []
    for car in sorted(p for p in root.iterdir() if p.is_dir()):
        if car.name not in gt:
            print(f"skip {car.name}: not in new_damages.json")
            continue
        for view in View:
            rp = car / "return" / f"{view.value}.jpg"
            if not rp.is_file():
                continue
            pp = car / "pickup" / f"{view.value}.jpg"
            preds = compare.compare_view(view, pp.read_bytes() if pp.is_file() else None, rp.read_bytes())
            gt_boxes = gt[car.name].get(view.value, [])
            name = f"{car.name}/{view.value}"
            cases.append(metrics.Case([metrics.Pred(d.bbox, d.is_new, d.confidence) for d in preds], gt_boxes, name))
            details.append({"case": name, "gt_new": gt_boxes,
                            "pred": [{"bbox": d.bbox, "type": d.type.value, "is_new": d.is_new, "confidence": d.confidence} for d in preds]})

    if not cases:
        raise SystemExit("no pairs found")
    thresholds = [round(0.30 + 0.05 * i, 2) for i in range(14)]  # 0.30 .. 0.95
    reports = metrics.sweep(cases, thresholds, args.iou)
    print(f"{len(cases)} views, {reports[0].gt} really-new damages\n")
    print(f"{'thr':>5} {'prec':>6} {'recall':>7} {'rec+rev':>8} {'TP':>4} {'FP':>4} {'FN':>4} {'review':>7}")
    for r in reports:
        print(f"{r.threshold:>5.2f} {r.precision:>6.3f} {r.recall:>7.3f} {r.recall_with_review:>8.3f} {r.tp:>4} {r.fp:>4} {r.fn:>4} {r.review:>7}")
    best = metrics.suggest_threshold(reports, args.min_precision)
    at_075 = next(r for r in reports if r.threshold == 0.75)
    print("\ncurrent gateway threshold 0.75:", at_075.as_dict())
    print("wrongly charged views at 0.75:", at_075.wrong or "none")
    if best:
        print(f"suggested CONFIDENCE_THRESHOLD (lowest with precision >= {args.min_precision}): {best.threshold}")
    else:
        print(f"no threshold reaches precision {args.min_precision}: keep more damages in staff review")

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    path = out / "change_detection.json"
    path.write_text(json.dumps({
        "weights": args.weights, "iou": args.iou, "views": len(cases), "gt_new": reports[0].gt,
        "sweep": [r.as_dict() for r in reports], "suggested_threshold": best.threshold if best else None,
        "cases": details,
    }, indent=2), encoding="utf-8")
    print("wrote", path)


if __name__ == "__main__":
    main()
