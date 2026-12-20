"""
Shield PPE Model — Training v5

Trains from yolov8n.pt (COCO pretrained) on the full v5_merged dataset
(~65k images, ~193k annotations across 5 PPE classes). This is the first
"Shield" branded run — output lives in shield/5/.

Starting weights:
  yolov8n.pt is auto-downloaded by ultralytics on first use. Pass --weights
  to override with a local checkpoint or a different ultralytics model.

Hyperparameter rationale:
  - epochs: 75
      Each epoch covers ~65k images. patience=15 early-stops if it plateaus.

  - batch: 32
      Fits in 24GB VRAM (RTX 3090/4090) at 640px. Use --batch 16 if OOM.

  - lr0: 0.005
      Conservative fine-tuning rate from COCO pretrained weights into the
      PPE domain. Half of the ultralytics default (0.01).

  - dropout, mixup, copy_paste, cos_lr
      Standard regularisation for a diverse multi-source dataset.

  - project: "shield", name: "5"
      All detection runs live under shield/<version>.

Usage (on Vast.ai):
    cd /workspace/Project_Haven
    HAVEN_PROJECT_ROOT=/workspace/Project_Haven HAVEN_VENV=none \\
        bash scripts/run_training_safe.sh --script train_v5.py

    # or directly:
    python scripts/train_v5.py [--device 0] [--batch 32] [--epochs 75]
"""

import argparse
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(
        description="Shield PPE v5 training on full merged dataset"
    )
    parser.add_argument("--device",  default="0",          help="GPU device index (default: 0)")
    parser.add_argument("--batch",   type=int, default=32,  help="Batch size (default: 32, try 16 if OOM)")
    parser.add_argument("--imgsz",   type=int, default=640, help="Input image size (default: 640)")
    parser.add_argument("--epochs",  type=int, default=75,  help="Training epochs (default: 75)")
    parser.add_argument("--workers", type=int, default=8,   help="Dataloader workers (default: 8)")
    parser.add_argument("--weights", default="yolov8n.pt",  help="Starting weights (default: yolov8n.pt, auto-downloaded)")
    parser.add_argument("--resume",  action="store_true",   help="Resume from last checkpoint")
    args = parser.parse_args()

    if args.resume:
        weights = Path("runs/detect/shield/5/weights/last.pt")
        if not weights.exists():
            print(f"ERROR: --resume requested but no checkpoint at {weights}")
            sys.exit(1)
    else:
        # ultralytics auto-downloads yolov8n.pt on first use if not present locally
        weights = args.weights

    data = Path("Haven_trainingdata/v5_merged/data.yaml")
    if not data.exists():
        print(f"ERROR: Could not find dataset at {data}")
        sys.exit(1)

    print("=" * 60)
    print("Shield PPE Model — Training v5")
    print("=" * 60)
    print(f"  Weights : {weights}")
    print(f"  Data    : {data}")
    print(f"  Device  : {args.device}")
    print(f"  Batch   : {args.batch}")
    print(f"  Img size: {args.imgsz}")
    print(f"  Epochs  : {args.epochs}")
    print("=" * 60)

    try:
        from ultralytics import YOLO
    except ImportError:
        print("ERROR: ultralytics not installed. Run: pip install ultralytics")
        sys.exit(1)

    model = YOLO(str(weights))

    # When resuming, ultralytics restores hyperparameters from the checkpoint.
    # Pass only resume=True plus device/workers (they're not baked into the ckpt).
    if args.resume:
        results = model.train(resume=True, device=args.device, workers=args.workers)
    else:
        results = model.train(
            data=str(data),
            epochs=args.epochs,
            patience=15,
            batch=args.batch,
            imgsz=args.imgsz,
            device=args.device,
            workers=args.workers,
            dropout=0.1,
            mixup=0.1,
            copy_paste=0.1,
            lr0=0.005,
            cos_lr=True,
            optimizer="auto",
            momentum=0.937,
            weight_decay=0.0005,
            warmup_epochs=3.0,
            mosaic=1.0,
            close_mosaic=10,
            amp=True,               # NVIDIA: AMP is safe and ~30% faster; was False for ROCm
            project="shield",
            name="5",
            exist_ok=True,
            save=True,
            plots=True,
            verbose=True,
        )

    print("\n" + "=" * 60)
    print("Shield v5 training complete!")
    print("Results saved to: shield/5/")
    print("=" * 60)

    if hasattr(results, "results_dict"):
        rd = results.results_dict
        print(f"  mAP@50:    {rd.get('metrics/mAP50(B)', 'N/A')}")
        print(f"  mAP@50-95: {rd.get('metrics/mAP50-95(B)', 'N/A')}")
        print(f"  Precision: {rd.get('metrics/precision(B)', 'N/A')}")
        print(f"  Recall:    {rd.get('metrics/recall(B)', 'N/A')}")


if __name__ == "__main__":
    main()
