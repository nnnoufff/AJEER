"""Train the damage segmentation model (YOLOv8-seg).

From backend/vision:
  python scripts/train.py --data ../../data/yolo/data.yaml --model yolov8s-seg.pt --epochs 100
  # then copy the best weights to where the service loads them:
  cp runs/segment/damage/weights/best.pt ../../data/models/damage-seg.pt

--model yolov8n-seg.pt / yolov8s-seg.pt downloads COCO-pretrained weights (recommended).
--model yolov8n-seg.yaml trains from scratch (no download; only for smoke tests).
Fine-tune on CarDD first (if its licence allows your use), then on our own photos with --model <cardd best.pt>.
"""

import argparse

import _common  # noqa: F401  (sys.path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--model", default="yolov8s-seg.pt")
    ap.add_argument("--epochs", type=int, default=100)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--device", default="cpu", help="cpu, 0, 0,1 ...")
    ap.add_argument("--project", default="runs/segment")
    ap.add_argument("--name", default="damage")
    ap.add_argument("--patience", type=int, default=30)
    ap.add_argument("--plots", action="store_true")
    args = ap.parse_args()

    from ultralytics import YOLO

    model = YOLO(args.model)
    model.train(
        data=args.data, epochs=args.epochs, imgsz=args.imgsz, batch=args.batch, device=args.device,
        project=args.project, name=args.name, patience=args.patience, plots=args.plots, exist_ok=True,
        # Car photos: left/right flips are fine (parts are mapped after detection), vertical flips are not.
        fliplr=0.5, flipud=0.0,
    )
    print("best weights:", model.trainer.best)


if __name__ == "__main__":
    main()
