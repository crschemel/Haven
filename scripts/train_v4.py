"""
Haven PPE Model — Training v4 Launch Script

Resumes training from the best v3 weights with improved hyperparameters
targeting the issues observed in the v3 (50-epoch) training run:

Hyperparameter changes from v3 and rationale:
  - epochs: 50 -> 150
      Loss curves were still decreasing at epoch 50, indicating the model
      had not converged. Giving it 3x more runway to find a better minimum.

  - patience: 10 -> 25
      With a lower learning rate and cosine schedule, improvements come in
      smaller increments. A longer patience window prevents premature early
      stopping during flat plateaus.

  - dropout: 0.0 -> 0.1
      Val cls_loss started increasing around epoch 45 while train cls_loss
      continued decreasing — a clear overfitting signal on the classification
      head. Dropout regularizes the head and should close the train/val gap.

  - mixup: 0.0 -> 0.1
      Stronger augmentation to improve generalization. Mixup creates convex
      combinations of training images, which acts as a soft regularizer and
      is especially effective for small datasets.

  - copy_paste: 0.0 -> 0.1
      Copy-paste augmentation places object crops onto new backgrounds.
      Particularly useful for under-represented classes (Gloves, Goggles,
      Boots) where the model may not have seen enough diverse examples.

  - lr0: 0.01 -> 0.005
      Lower initial LR for fine-tuning. The model already learned useful
      features in v3; a smaller step size preserves those while refining
      the decision boundaries.

  - cos_lr: False -> True
      Cosine annealing provides a smooth LR decay that allows the model
      to explore broadly early on, then converge gently. Better than the
      default linear decay for long training runs.

  - imgsz: 640 (with 1280 option)
      640 is the standard size for balanced speed/accuracy. The commented
      1280 option is available for testing detection of small PPE items
      (gloves, goggles) at a distance, at the cost of ~4x more VRAM.

Usage:
    # On the home server, ROCm/PyTorch env at /mnt/nvme/ml/:
    #   source /opt/ml/venv/bin/activate
    #   cd /mnt/nvme/ml/Project_Haven
    #   python scripts/train_v4.py --device 0

    python scripts/train_v4.py [--device DEVICE] [--batch BATCH] [--imgsz IMGSZ]
"""

import argparse
import sys
from pathlib import Path


def find_best_weights():
    """Locate the best weights from prior training runs."""
    candidates = [
        Path("Haven_v3/weights/best.pt"),
        Path("training/weights/best.pt"),
        Path("Haven/weights/best.pt"),
        Path("weights/best.pt"),
        Path("Haven/v3/ppe_v3/weights/best.pt"),
        Path("Haven/v2/ppe_v2/weights/best.pt"),
    ]
    for p in candidates:
        if p.exists():
            return p
    return None


def main():
    parser = argparse.ArgumentParser(
        description="Haven PPE v4 training — improved hyperparameters for convergence"
    )
    parser.add_argument(
        "--device", default="0",
        help="Device for training: 0 for first GPU, cpu for CPU (default: 0)"
    )
    parser.add_argument(
        "--batch", type=int, default=16,
        help="Batch size (default: 16, reduce if OOM)"
    )
    parser.add_argument(
        "--imgsz", type=int, default=640,
        help="Input image size (default: 640, try 1280 for small objects)"
    )
    parser.add_argument(
        "--epochs", type=int, default=150,
        help="Total training epochs (default: 150)"
    )
    parser.add_argument(
        "--resume", action="store_true",
        help="Resume from last checkpoint instead of starting fresh from best weights"
    )
    parser.add_argument(
        "--workers", type=int, default=8,
        help="Dataloader workers (default: 8)"
    )
    args = parser.parse_args()

    # Find best weights from previous training
    weights = find_best_weights()
    if weights is None:
        print("ERROR: Could not find best.pt weights from prior training.")
        print("Searched paths:")
        print("  - training/weights/best.pt")
        print("  - Haven/weights/best.pt")
        print("  - weights/best.pt")
        print("  - Haven/v3/ppe_v3/weights/best.pt")
        print("  - Haven/v2/ppe_v2/weights/best.pt")
        sys.exit(1)

    print(f"Found weights: {weights}")
    print(f"Device: {args.device}")
    print(f"Image size: {args.imgsz}")
    print(f"Batch size: {args.batch}")
    print(f"Epochs: {args.epochs}")

    try:
        from ultralytics import YOLO
    except ImportError:
        print("ERROR: ultralytics not installed. Run: pip install ultralytics")
        sys.exit(1)

    # ROCm 6.2 workaround: box_iou in ultralytics/utils/metrics.py is patched
    # directly on the homeserver to force CPU execution (avoids CUDA driver error 209).
    # See the source patch at: /opt/ml/venv/lib/python3.12/site-packages/ultralytics/utils/metrics.py
    print("Note: Relies on source-patched box_iou for ROCm stability")

    model = YOLO(str(weights))

    # Training v4 hyperparameters
    # See docstring at top of file for rationale on each change.
    results = model.train(
        data="data.yaml",
        epochs=args.epochs,
        patience=25,            # was 10: allow longer plateaus with cosine LR
        batch=args.batch,
        imgsz=args.imgsz,       # default 640; use --imgsz 1280 for small object testing
        device=args.device,
        workers=args.workers,

        # Regularization — combat cls_loss overfitting seen in v3
        dropout=0.1,            # was 0.0: regularize classification head

        # Augmentation — stronger augmentation for better generalization
        mixup=0.1,              # was 0.0: soft regularizer via image blending
        copy_paste=0.1,         # was 0.0: augments underrepresented classes

        # Learning rate — lower for fine-tuning, cosine for smooth decay
        lr0=0.005,              # was 0.01: smaller steps preserve learned features
        cos_lr=True,            # was False: cosine annealing for long runs

        # Keep these from v3 (they worked well)
        optimizer="auto",
        momentum=0.937,
        weight_decay=0.0005,
        warmup_epochs=3.0,
        mosaic=1.0,
        close_mosaic=10,
        amp=False,              # Disabled: AMP + ROCm 6.2 causes driver crashes

        # Output
        project="training",
        name="v4",
        exist_ok=True,
        save=True,
        plots=True,
        verbose=True,
    )

    print("\n" + "=" * 60)
    print("Training v4 complete!")
    print(f"Results saved to: training/v4/")
    print("=" * 60)

    # Print final metrics
    if hasattr(results, "results_dict"):
        rd = results.results_dict
        print(f"  mAP@50:    {rd.get('metrics/mAP50(B)', 'N/A')}")
        print(f"  mAP@50-95: {rd.get('metrics/mAP50-95(B)', 'N/A')}")
        print(f"  Precision: {rd.get('metrics/precision(B)', 'N/A')}")
        print(f"  Recall:    {rd.get('metrics/recall(B)', 'N/A')}")


if __name__ == "__main__":
    main()
