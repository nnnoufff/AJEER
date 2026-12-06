"""Quick visual check: run the model on one photo, or a pickup/return pair, and save overlays.

From backend/vision:
  python scripts/predict.py --weights ../../data/models/damage-seg.pt --image photo.jpg --view rear_left
  python scripts/predict.py --weights ... --pickup p.jpg --return r.jpg --view rear_left
Prints the Damage JSON and writes *_overlay.jpg next to --out.
"""

import argparse
import json
from pathlib import Path

import cv2

import _common  # noqa: F401

from ajeer_contracts.common import View
from app.core import compare, detect

COLOURS = {True: (43, 51, 196), False: (140, 140, 140), None: (31, 95, 154)}  # BGR: new red, old grey, review sand


def draw(image_bytes: bytes, damages, path: Path):
    img, scale = detect.decode_image_with_scale(image_bytes)  # bboxes are in original pixels
    for d in damages:
        x1, y1, x2, y2 = (int(v * scale) for v in d.bbox)
        c = COLOURS[d.is_new]
        cv2.rectangle(img, (x1, y1), (x2, y2), c, 3)
        cv2.putText(img, f"{d.type.value} {d.confidence:.2f} {d.part}", (x1, max(20, y1 - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.7, c, 2)
    cv2.imwrite(str(path), img)
    print("wrote", path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--weights", required=True)
    ap.add_argument("--view", required=True, choices=[v.value for v in View])
    ap.add_argument("--image")
    ap.add_argument("--pickup")
    ap.add_argument("--return", dest="ret")
    ap.add_argument("--out", default="reports")
    args = ap.parse_args()

    detect.set_model(detect.load_model(args.weights))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    view = View(args.view)
    if args.image:
        data = Path(args.image).read_bytes()
        damages = detect.segment_damages(data, view)
        draw(data, damages, out / f"{Path(args.image).stem}_overlay.jpg")
    elif args.ret:
        rb = Path(args.ret).read_bytes()
        pb = Path(args.pickup).read_bytes() if args.pickup else None
        damages = compare.compare_view(view, pb, rb)
        draw(rb, damages, out / f"{Path(args.ret).stem}_compare_overlay.jpg")
    else:
        raise SystemExit("give --image, or --return (and --pickup)")
    print(json.dumps([d.model_dump(mode="json") for d in damages], indent=2))


if __name__ == "__main__":
    main()
