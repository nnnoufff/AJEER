"""COCO instance-segmentation export -> YOLOv8-seg dataset with our DamageType classes.

Works for CarDD (COCO) and for a CVAT / Roboflow / Label Studio "COCO segmentation" export
of our own photos. Category names are mapped with app.core.detect.to_damage_type:
CarDD "glass shatter" -> broken_glass, "lamp broken" -> broken_lamp, "tire flat" -> dropped.

Examples (from backend/vision):
  # one COCO file, split by car so the same car is never in train and val:
  python scripts/prepare_dataset.py --coco ../../data/raw/ours/annotations.json \
      --images ../../data/raw/ours/images --out ../../data/yolo --group-regex '^(CAR-\\d+)'

  # CarDD comes already split:
  python scripts/prepare_dataset.py --coco data/CarDD_COCO/annotations/instances_train2017.json \
      --images data/CarDD_COCO/train2017 --split train --out ../../data/yolo
  python scripts/prepare_dataset.py --coco .../instances_val2017.json --images .../val2017 --split val --out ../../data/yolo
"""

import argparse
import json
import random
import re
import shutil
from collections import Counter, defaultdict
from pathlib import Path

from _common import CLASSES

from app.core.detect import to_damage_type


def polygon_lines(ann: dict, cls: int, w: int, h: int) -> list[str]:
    seg = ann.get("segmentation")
    polys = []
    if isinstance(seg, list) and seg:
        polys = [p for p in seg if len(p) >= 6]
    if not polys:  # RLE / box-only annotation: fall back to the box as a polygon
        x, y, bw, bh = ann["bbox"]
        polys = [[x, y, x + bw, y, x + bw, y + bh, x, y + bh]]
    lines = []
    for p in polys:
        xs = [min(max(v / w, 0.0), 1.0) for v in p[0::2]]
        ys = [min(max(v / h, 0.0), 1.0) for v in p[1::2]]
        lines.append(f"{cls} " + " ".join(f"{x:.6f} {y:.6f}" for x, y in zip(xs, ys)))
    return lines


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--coco", required=True)
    ap.add_argument("--images", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--split", choices=["train", "val", "test", "auto"], default="auto")
    ap.add_argument("--val-frac", type=float, default=0.2)
    ap.add_argument("--test-frac", type=float, default=0.0)
    ap.add_argument("--group-regex", default=None, help="regex on the file name; its first group keeps photos of one car together")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    coco = json.loads(Path(args.coco).read_text(encoding="utf-8"))
    cat_to_cls, dropped = {}, []
    for c in coco["categories"]:
        t = to_damage_type(c["name"])
        if t is None:
            dropped.append(c["name"])
        else:
            cat_to_cls[c["id"]] = CLASSES.index(t.value)
    print("category mapping:", {c["name"]: (CLASSES[cat_to_cls[c["id"]]] if c["id"] in cat_to_cls else "DROPPED") for c in coco["categories"]})

    anns = defaultdict(list)
    for a in coco["annotations"]:
        anns[a["image_id"]].append(a)

    images = coco["images"]
    split_of = {}
    if args.split != "auto":
        split_of = {im["id"]: args.split for im in images}
    else:
        def group(im):
            if args.group_regex:
                m = re.search(args.group_regex, Path(im["file_name"]).name)
                if m:
                    return m.group(1)
            return im["file_name"]
        groups = sorted({group(im) for im in images})
        random.Random(args.seed).shuffle(groups)
        n_val = round(len(groups) * args.val_frac)
        n_test = round(len(groups) * args.test_frac)
        gsplit = {g: ("test" if i < n_test else "val" if i < n_test + n_val else "train") for i, g in enumerate(groups)}
        split_of = {im["id"]: gsplit[group(im)] for im in images}

    out = Path(args.out)
    counts, inst = Counter(), Counter()
    missing = 0
    for im in images:
        src = Path(args.images) / im["file_name"]
        if not src.is_file():
            missing += 1
            continue
        split = split_of[im["id"]]
        (out / "images" / split).mkdir(parents=True, exist_ok=True)
        (out / "labels" / split).mkdir(parents=True, exist_ok=True)
        name = Path(im["file_name"]).name
        shutil.copy2(src, out / "images" / split / name)
        lines = []
        for a in anns[im["id"]]:
            if a["category_id"] in cat_to_cls:
                cls = cat_to_cls[a["category_id"]]
                lines += polygon_lines(a, cls, im["width"], im["height"])
                inst[CLASSES[cls]] += 1
        (out / "labels" / split / (Path(name).stem + ".txt")).write_text("\n".join(lines), encoding="utf-8")
        counts[split] += 1

    yaml = out / "data.yaml"
    splits = sorted({p.name for p in (out / "images").iterdir()}) if (out / "images").exists() else []
    lines = [f"path: {out.resolve()}"] + [f"{s}: images/{s}" for s in splits] + ["names:"] + [f"  {i}: {n}" for i, n in enumerate(CLASSES)]
    yaml.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"images per split: {dict(counts)} · instances: {dict(inst)} · missing files: {missing}")
    if dropped:
        print("dropped categories (not a DamageType):", dropped)
    print("wrote", yaml)


if __name__ == "__main__":
    main()
