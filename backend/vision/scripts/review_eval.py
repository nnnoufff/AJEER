"""Evaluate the model on your own photos without drawing labels: run it, review each box, score.

1) Put photos like this (file name = the view, English or Arabic):
     <data>/pickup/<car>/front.jpg, rear_left.jpg, ...     (أمام.jpg, خلف يسار.jpg also work)
     <data>/return/<car>/front.jpg, ...                    same car folder name and view as at pickup
   Return photos are compared with the pickup photo of the same car and view, exactly like the site.

2) python scripts/review_eval.py run   --data <data> --weights ../../data/models/damage-yolov8s.pt
   -> <data>/eval_out/overlays/*.jpg   photos with numbered boxes
   -> <data>/eval_out/review.csv       one row per box: fill the "truth" column
        pickup rows: damage | false            (is the box a real damage?)
        return rows: new | old | false         (really new since pickup, already there at pickup, not a damage)
   -> <data>/eval_out/missed.csv       one row per photo: how many real damages got NO box
        pickup: real damages missed · return: really-new damages missed

3) python scripts/review_eval.py score --data <data>
   -> precision / recall, false alarms, wrong charges, a threshold table and report.md for your report.

Boxes are produced with a low score floor (0.1) so the threshold table can go below the
service's 0.4; the rows at >= 0.4 are what the site shows. score applies the per-type minimums
(VISION_CLASS_MIN_SCORE, e.g. broken_glass 0.8) like the site; use --all-types to see every box.
"""

import argparse
import csv
import json
import sys
from pathlib import Path

import cv2

import _common  # noqa: F401

from ajeer_contracts.common import View
from app.config import settings
from app.core import compare, detect, metrics

IMG_EXT = {".jpg", ".jpeg", ".png", ".webp"}
AR_VIEWS = {
    "أمام": "front", "الأمام": "front", "امام": "front", "خلف": "rear", "الخلف": "rear",
    "يمين": "right", "اليمين": "right", "يسار": "left", "اليسار": "left",
    "أمام يمين": "front_right", "امام يمين": "front_right", "أمام يسار": "front_left", "امام يسار": "front_left",
    "خلف يمين": "rear_right", "خلف يسار": "rear_left",
}
FLOOR = 0.1
COLOURS = {"pickup": (0, 215, 255), True: (43, 51, 196), False: (150, 150, 150), None: (0, 140, 255)}


def view_of(path: Path) -> View | None:
    stem = path.stem.strip().lower().replace("-", "_").replace(" ", "_")
    if stem in {v.value for v in View}:
        return View(stem)
    ar = AR_VIEWS.get(path.stem.strip().replace("_", " "))
    return View(ar) if ar else None


def photos(folder: Path) -> dict[str, dict[View, Path]]:
    """{car: {view: path}}; warns about files whose name is not a view."""
    out: dict[str, dict[View, Path]] = {}
    if not folder.is_dir():
        return out
    for car in sorted(p for p in folder.iterdir() if p.is_dir()):
        for f in sorted(car.iterdir()):
            if f.suffix.lower() not in IMG_EXT:
                continue
            v = view_of(f)
            if v is None:
                print(f"  skip {f}: name is not a view (front, rear_left, أمام, خلف يسار, ...)")
                continue
            out.setdefault(car.name, {})[v] = f
    return out


def draw(image_bytes: bytes, damages, colour_of, path: Path):
    img, scale = detect.decode_image_with_scale(image_bytes)
    t = max(2, img.shape[1] // 400)
    for n, d in enumerate(damages, 1):
        x1, y1, x2, y2 = (int(v * scale) for v in d.bbox)
        c = colour_of(d)
        cv2.rectangle(img, (x1, y1), (x2, y2), c, t)
        label = f"{n}"
        fs = max(0.8, img.shape[1] / 1200)
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, fs, t)
        y0 = max(th + 8, y1)
        cv2.rectangle(img, (x1, y0 - th - 8), (x1 + tw + 10, y0), c, -1)
        cv2.putText(img, label, (x1 + 5, y0 - 5), cv2.FONT_HERSHEY_SIMPLEX, fs, (255, 255, 255), t)
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), img)


def cmd_run(args):
    data = Path(args.data)
    out = data / "eval_out"
    settings.min_score = FLOOR
    class_min = dict(settings.class_min_score)
    settings.class_min_score = {}  # keep every box so the score step can test any threshold
    detect.set_model(detect.load_model(args.weights))
    print("car filter:", "on" if detect.get_car_locator() else "OFF (could not load yolov8n.pt)")
    pick, ret = photos(data / "pickup"), photos(data / "return")
    if not pick and not ret:
        sys.exit(f"no photos under {data}/pickup or {data}/return")
    rows, missed = [], []

    for car, views in pick.items():
        for view, f in views.items():
            ds = detect.segment_damages(f.read_bytes(), view)
            ov = out / "overlays" / f"pickup_{car}_{view.value}.jpg"
            draw(f.read_bytes(), ds, lambda d: COLOURS["pickup"], ov)
            for n, d in enumerate(ds, 1):
                rows.append(["pickup", car, view.value, n, d.type.value, d.part, d.confidence, "", "", ov.name])
            missed.append(["pickup", car, view.value, 0, ov.name])
            print(f"  pickup {car}/{view.value}: {len(ds)} boxes")

    for car, views in ret.items():
        for view, f in views.items():
            p = pick.get(car, {}).get(view)
            ds = compare.compare_view(view, p.read_bytes() if p else None, f.read_bytes())
            ov = out / "overlays" / f"return_{car}_{view.value}.jpg"
            draw(f.read_bytes(), ds, lambda d: COLOURS[d.is_new], ov)
            for n, d in enumerate(ds, 1):
                is_new = {True: "new", False: "old", None: "staff"}[d.is_new]
                rows.append(["return", car, view.value, n, d.type.value, d.part, d.confidence, is_new, "", ov.name])
            missed.append(["return", car, view.value, 0, ov.name])
            print(f"  return {car}/{view.value}: {len(ds)} boxes" + ("" if p else "  (no pickup photo for this view)"))

    out.mkdir(parents=True, exist_ok=True)
    with open(out / "review.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["stage", "car", "view", "box", "type", "part", "confidence", "model_says", "truth", "note", "overlay"])
        w.writerows(rows)
    with open(out / "missed.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["stage", "car", "view", "missed", "overlay"])
        w.writerows(missed)
    (out / "run.json").write_text(json.dumps({"class_min_score": class_min}), encoding="utf-8")
    print(f"\n{len(rows)} boxes on {len(missed)} photos -> {out}")
    print("Now open the overlays, fill 'truth' in review.csv (pickup: damage/false · return: new/old/false)")
    print("and 'missed' in missed.csv, save, then run:  python scripts/review_eval.py score --data", args.data)


def cmd_score(args):
    out = Path(args.data) / "eval_out"
    with open(out / "review.csv", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    with open(out / "missed.csv", encoding="utf-8-sig") as fh:
        missed = list(csv.DictReader(fh))

    run = json.loads((out / "run.json").read_text(encoding="utf-8")) if (out / "run.json").exists() else {}
    class_min = {} if args.all_types else run.get("class_min_score", {})
    problems = []
    pick, ret = [], []
    for i, r in enumerate(rows, 2):
        truth = (r["truth"] or "").strip().lower()
        allowed = metrics.PICKUP_TRUTH if r["stage"] == "pickup" else metrics.RETURN_TRUTH
        if truth not in allowed:
            problems.append(f"review.csv line {i} ({r['stage']} {r['car']}/{r['view']} box {r['box']}): truth '{r['truth']}' should be one of {sorted(allowed)}")
            continue
        conf = float(r["confidence"])
        if conf < class_min.get(r["type"], 0.0):
            continue  # the site drops this type below its own minimum (VISION_CLASS_MIN_SCORE)
        if r["stage"] == "pickup":
            pick.append(metrics.ReviewRow(conf, truth, type=r["type"]))
        else:
            is_new = {"new": True, "old": False, "staff": None}[r["model_says"]]
            ret.append(metrics.ReviewRow(conf, truth, is_new, r["type"]))
    if problems:
        print("\n".join(problems[:30]))
        sys.exit(f"\nfix {len(problems)} row(s) in review.csv and run score again")
    m_pick = sum(int(r["missed"] or 0) for r in missed if r["stage"] == "pickup")
    m_ret = sum(int(r["missed"] or 0) for r in missed if r["stage"] == "return")

    report = {"photos": {"pickup": sum(r["stage"] == "pickup" for r in missed), "return": sum(r["stage"] == "return" for r in missed)}}
    lines = ["# Vision evaluation on our photos", ""]
    if pick or m_pick:
        sweep = [metrics.score_pickup(pick, m_pick, round(t, 2)) for t in [0.1 + 0.05 * i for i in range(17)]]
        at = metrics.score_pickup(pick, m_pick, settings.min_score if args.service_min is None else args.service_min)
        report["pickup"] = {"at_service_threshold": at, "sweep": sweep}
        print("\nPICKUP (single photo detection)")
        print(f"{'thr':>5} {'boxes':>6} {'TP':>4} {'false':>6} {'prec':>6} {'recall':>7}")
        for s in sweep:
            print(f"{s['threshold']:>5.2f} {s['boxes']:>6} {s['tp']:>4} {s['false_alarms']:>6} {_f(s['precision']):>6} {_f(s['recall']):>7}")
        print(f"site (min score {at['threshold']}): precision {_f(at['precision'])}, recall {_f(at['recall'])}, false alarms {at['false_alarms']}")
        lines += ["## Pickup (damage detection on one photo)", "",
                  f"- Photos: {report['photos']['pickup']} · real damages: {at['real_damages']}",
                  f"- At the site's minimum score {at['threshold']}: precision **{_f(at['precision'])}**, recall **{_f(at['recall'])}**, false alarms {at['false_alarms']}", ""]
    if ret or m_ret:
        sweep = [metrics.score_return(ret, m_ret, round(t, 2)) for t in [0.4 + 0.05 * i for i in range(12)]]
        cur = metrics.score_return(ret, m_ret, args.gateway_threshold)
        safe = next((s for s in sweep if s["wrongly_charged"] == 0 and s["charged"] > 0), None)
        report["return"] = {"at_gateway_threshold": cur, "sweep": sweep, "lowest_threshold_without_wrong_charges": safe and safe["threshold"]}
        print("\nRETURN (new vs pre-existing, what the gateway would charge)")
        print(f"{'thr':>5} {'charged':>8} {'correct':>8} {'WRONG':>6} {'staff':>6} {'prec':>6} {'recall':>7} {'+staff':>7}")
        for s in sweep:
            print(f"{s['threshold']:>5.2f} {s['charged']:>8} {s['charged_correct']:>8} {s['wrongly_charged']:>6} {s['to_staff']:>6} "
                  f"{_f(s['charge_precision']):>6} {_f(s['new_recall_charged']):>7} {_f(s['new_recall_with_staff']):>7}")
        print(f"gateway threshold {args.gateway_threshold}: {cur['wrongly_charged']} wrong charge(s), "
              f"{cur['charged_correct']}/{cur['really_new']} really-new damages charged, {cur['to_staff']} sent to staff")
        if cur["new_called_old"]:
            print(f"warning: {cur['new_called_old']} really-new damage(s) were matched to a pickup damage (model said old)")
        print("lowest threshold with no wrong charge:", safe["threshold"] if safe else "none in 0.40-0.95")
        lines += ["## Return (new damage vs pre-existing)", "",
                  f"- Photos: {report['photos']['return']} · really-new damages: {cur['really_new']}",
                  f"- At CONFIDENCE_THRESHOLD {args.gateway_threshold}: charged {cur['charged']} "
                  f"(correct {cur['charged_correct']}, **wrong {cur['wrongly_charged']}**), sent to staff {cur['to_staff']}",
                  f"- Charge precision **{_f(cur['charge_precision'])}** · new-damage recall {_f(cur['new_recall_charged'])} "
                  f"(with staff review {_f(cur['new_recall_with_staff'])})",
                  f"- Lowest threshold with no wrong charge: {safe['threshold'] if safe else 'none in 0.40-0.95'}", ""]
    lines += ["Model: AUTOPS YOLOv8s-seg (CarDD-trained, leader-approved), car filter on. Scored by manual review of every box."]
    (out / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nwrote {out / 'report.md'} and report.json")


def _f(x):
    return "-" if x is None else f"{x:.2f}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--data", required=True)
    r.add_argument("--weights", required=True)
    s = sub.add_parser("score")
    s.add_argument("--data", required=True)
    s.add_argument("--gateway-threshold", type=float, default=0.75, help="CONFIDENCE_THRESHOLD in the gateway")
    s.add_argument("--service-min", type=float, default=None, help="vision VISION_MIN_SCORE (default: config, 0.4)")
    s.add_argument("--all-types", action="store_true", help="ignore the per-type minimums (to tune them)")
    args = ap.parse_args()
    cmd_run(args) if args.cmd == "run" else cmd_score(args)


if __name__ == "__main__":
    main()
