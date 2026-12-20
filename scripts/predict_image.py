"""Run Haven PPE detection on a single image (or directory/glob).

Usage:
    python scripts/predict_image.py path/to/image.jpg
    python scripts/predict_image.py path/to/folder/ --conf 0.3
    python scripts/predict_image.py img.jpg --weights runs/detect/shield/5/weights/best.pt
"""
import argparse
from pathlib import Path
from ultralytics import YOLO

DEFAULT_WEIGHTS = "runs/detect/shield/5_refined/weights/best.pt"
FALLBACK_WEIGHTS = "runs/detect/shield/5/weights/best.pt"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source", help="Image path, directory, or glob")
    ap.add_argument("--weights", default=None, help="Path to .pt weights")
    ap.add_argument("--conf", type=float, default=0.25, help="Confidence threshold")
    ap.add_argument("--imgsz", type=int, default=768, help="Inference image size")
    ap.add_argument("--device", default=None, help="cuda device, e.g. 0 or cpu")
    ap.add_argument("--no-save", action="store_true", help="Skip writing annotated image")
    args = ap.parse_args()

    weights = args.weights
    if weights is None:
        weights = DEFAULT_WEIGHTS if Path(DEFAULT_WEIGHTS).exists() else FALLBACK_WEIGHTS
    if not Path(weights).exists():
        raise SystemExit(f"Weights not found: {weights}")

    print(f"[predict] weights: {weights}")
    print(f"[predict] source : {args.source}")
    print(f"[predict] conf   : {args.conf}  imgsz: {args.imgsz}")

    model = YOLO(weights)
    results = model.predict(
        source=args.source,
        conf=args.conf,
        imgsz=args.imgsz,
        device=args.device,
        save=not args.no_save,
        verbose=False,
    )

    total = 0
    for r in results:
        img_name = Path(r.path).name
        if r.boxes is None or len(r.boxes) == 0:
            print(f"\n{img_name}: no detections")
            continue
        print(f"\n{img_name}: {len(r.boxes)} detection(s)")
        for box in r.boxes:
            cls = r.names[int(box.cls)]
            conf = float(box.conf)
            xyxy = [round(v, 1) for v in box.xyxy[0].tolist()]
            print(f"  {cls:<12} conf={conf:.2f}  bbox={xyxy}")
            total += 1

    if not args.no_save and results:
        out_dir = Path(results[0].save_dir)
        print(f"\n[predict] annotated images -> {out_dir}")
    print(f"[predict] total detections: {total}")


if __name__ == "__main__":
    main()
