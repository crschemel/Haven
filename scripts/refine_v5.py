"""
Shield PPE Model — v5 Refinement Pass

Short fine-tune over the Phase-1 best.pt at higher imgsz with a frozen
backbone, to squeeze additional accuracy out of the v5 model without
disturbing the learned representations.

Rationale:
  - Training at imgsz=768 gives better spatial detail on small PPE items
    (goggles, gloves) while the Pi still runs inference at imgsz=640.
  - lr0=0.001 is 5x lower than phase 1 — refinement, not re-learning.
  - freeze=10 locks the first 10 backbone layers so we only retrain head+neck.
  - Reduced augmentation (mixup=0, lower mosaic) — phase 1 already learned
    generalization; phase 3 is about precision on the existing distribution.

Usage (on schemhome):
    source /opt/ml/venv/bin/activate
    cd /mnt/nvme/ml/Project_Haven
    python scripts/refine_v5.py [--device 0] [--batch 16] [--imgsz 768]
"""

import argparse
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="Shield v5 refinement pass")
    parser.add_argument("--device",  default="0", help="GPU device index")
    parser.add_argument("--batch",   type=int, default=16,  help="Batch size (default 16 for imgsz=768)")
    parser.add_argument("--imgsz",   type=int, default=768, help="Input image size (default: 768)")
    parser.add_argument("--epochs",  type=int, default=15,  help="Refinement epochs (default: 15)")
    parser.add_argument("--workers", type=int, default=8,   help="Dataloader workers")
    parser.add_argument("--resume",  action="store_true",   help="Resume from last refinement checkpoint")
    args = parser.parse_args()

    weights = Path("runs/detect/shield/5/weights/best.pt")
    if not weights.exists():
        print(f"ERROR: Phase-1 best weights not found at {weights}")
        print("Run train_v5.py (or resume) to completion first.")
        sys.exit(1)

    data = Path("Haven_trainingdata/v5_merged/data.yaml")
    if not data.exists():
        print(f"ERROR: Dataset config missing at {data}")
        sys.exit(1)

    print("=" * 60)
    print("Shield PPE Model — v5 Refinement")
    print("=" * 60)
    print(f"  Weights : {weights}")
    print(f"  Data    : {data}")
    print(f"  Device  : {args.device}")
    print(f"  Batch   : {args.batch}")
    print(f"  Img size: {args.imgsz}")
    print(f"  Epochs  : {args.epochs}")
    print(f"  Freeze  : 10 (backbone)")
    print("=" * 60)

    try:
        from ultralytics import YOLO
    except ImportError:
        print("ERROR: ultralytics not installed.")
        sys.exit(1)

    model = YOLO(str(weights))

    results = model.train(
        data=str(data),
        epochs=args.epochs,
        patience=5,
        batch=args.batch,
        imgsz=args.imgsz,
        device=args.device,
        workers=args.workers,

        # Refinement-specific
        freeze=10,
        lr0=0.001,
        lrf=0.01,
        cos_lr=True,

        # Light augmentation for refinement
        dropout=0.05,
        mixup=0.0,
        copy_paste=0.0,
        mosaic=0.5,
        close_mosaic=5,

        # Inherited stable settings
        optimizer="auto",
        momentum=0.937,
        weight_decay=0.0005,
        warmup_epochs=1.0,
        amp=True,               # NVIDIA: AMP safe; was False for ROCm

        project="shield",
        name="5_refined",
        exist_ok=True,
        save=True,
        plots=True,
        verbose=True,
        resume=args.resume,
    )

    print("\n" + "=" * 60)
    print("Shield v5 refinement complete!")
    print("Results saved to: shield/5_refined/")
    print("=" * 60)

    if hasattr(results, "results_dict"):
        rd = results.results_dict
        print(f"  mAP@50:    {rd.get('metrics/mAP50(B)', 'N/A')}")
        print(f"  mAP@50-95: {rd.get('metrics/mAP50-95(B)', 'N/A')}")
        print(f"  Precision: {rd.get('metrics/precision(B)', 'N/A')}")
        print(f"  Recall:    {rd.get('metrics/recall(B)', 'N/A')}")


if __name__ == "__main__":
    main()
