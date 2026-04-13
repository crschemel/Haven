"""
Haven PPE Confidence Calibration Script

Runs inference on the validation set using the trained model, computes
precision-recall curves per class, and finds the optimal confidence
threshold per class that maximizes F1 score.

Outputs a calibration config snippet that can be pasted directly into
default.yaml's per_class_confidence section.

Usage:
    python scripts/calibrate_confidence.py --weights weights/best.pt --data data.yaml
    python scripts/calibrate_confidence.py --weights training/v4/weights/best.pt --data data.yaml --device 0
"""

import argparse
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import yaml


CLASS_NAMES = ["Hardhat", "Safety Vest", "Gloves", "Goggles", "Boots"]


def load_val_images(data_yaml: Path) -> list[Path]:
    """Load validation image paths from data.yaml."""
    with open(data_yaml) as f:
        cfg = yaml.safe_load(f)

    base = Path(cfg.get("path", "."))
    val_rel = cfg.get("val", "val/images")
    val_dir = base / val_rel

    if not val_dir.exists():
        print(f"ERROR: Validation directory not found: {val_dir}")
        sys.exit(1)

    exts = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
    images = sorted(f for f in val_dir.iterdir() if f.suffix.lower() in exts)
    return images


def load_ground_truth(image_path: Path, num_classes: int) -> list[dict]:
    """Load YOLO ground truth labels for an image.

    Returns list of {class_id, bbox_norm: [cx, cy, w, h]}.
    """
    label_path = Path(str(image_path).replace("/images/", "/labels/").replace("\\images\\", "\\labels\\"))
    label_path = label_path.with_suffix(".txt")

    if not label_path.exists():
        return []

    annotations = []
    for line in label_path.read_text().strip().splitlines():
        parts = line.strip().split()
        if len(parts) != 5:
            continue
        try:
            cid = int(parts[0])
            cx, cy, w, h = float(parts[1]), float(parts[2]), float(parts[3]), float(parts[4])
            if 0 <= cid < num_classes:
                annotations.append({"class_id": cid, "bbox_norm": [cx, cy, w, h]})
        except ValueError:
            continue
    return annotations


def norm_to_xyxy(bbox_norm, img_w, img_h):
    """Convert YOLO normalized [cx, cy, w, h] to [x1, y1, x2, y2] in pixels."""
    cx, cy, w, h = bbox_norm
    x1 = (cx - w / 2) * img_w
    y1 = (cy - h / 2) * img_h
    x2 = (cx + w / 2) * img_w
    y2 = (cy + h / 2) * img_h
    return [x1, y1, x2, y2]


def compute_iou(box_a, box_b):
    """Compute IoU between two [x1, y1, x2, y2] boxes."""
    x1 = max(box_a[0], box_b[0])
    y1 = max(box_a[1], box_b[1])
    x2 = min(box_a[2], box_b[2])
    y2 = min(box_a[3], box_b[3])

    if x2 <= x1 or y2 <= y1:
        return 0.0

    inter = (x2 - x1) * (y2 - y1)
    area_a = (box_a[2] - box_a[0]) * (box_a[3] - box_a[1])
    area_b = (box_b[2] - box_b[0]) * (box_b[3] - box_b[1])

    return inter / (area_a + area_b - inter + 1e-6)


def match_detections(detections, ground_truths, iou_threshold=0.5):
    """Match detections to ground truths per class.

    Returns per-class lists of (confidence, is_tp) tuples and gt counts.
    """
    per_class_matches = defaultdict(list)  # class_id -> [(confidence, is_tp)]
    per_class_gt_count = defaultdict(int)  # class_id -> total GT boxes

    for gt in ground_truths:
        per_class_gt_count[gt["class_id"]] += 1

    # Sort detections by confidence descending
    sorted_dets = sorted(detections, key=lambda d: d["confidence"], reverse=True)

    matched_gts = set()  # indices of matched GT boxes

    for det in sorted_dets:
        cid = det["class_id"]
        best_iou = 0.0
        best_gt_idx = -1

        for i, gt in enumerate(ground_truths):
            if gt["class_id"] != cid or i in matched_gts:
                continue
            iou = compute_iou(det["bbox"], gt["bbox_pixel"])
            if iou > best_iou:
                best_iou = iou
                best_gt_idx = i

        if best_iou >= iou_threshold and best_gt_idx >= 0:
            per_class_matches[cid].append((det["confidence"], True))
            matched_gts.add(best_gt_idx)
        else:
            per_class_matches[cid].append((det["confidence"], False))

    return per_class_matches, dict(per_class_gt_count)


def compute_pr_curve(matches, gt_count):
    """Compute precision-recall curve from sorted (confidence, is_tp) pairs.

    Returns (thresholds, precisions, recalls, f1_scores).
    """
    if gt_count == 0:
        return [], [], [], []

    # Sort by confidence descending
    sorted_matches = sorted(matches, key=lambda x: x[0], reverse=True)

    thresholds = []
    precisions = []
    recalls = []
    f1_scores = []

    tp_cumsum = 0
    fp_cumsum = 0

    for conf, is_tp in sorted_matches:
        if is_tp:
            tp_cumsum += 1
        else:
            fp_cumsum += 1

        precision = tp_cumsum / (tp_cumsum + fp_cumsum) if (tp_cumsum + fp_cumsum) > 0 else 0
        recall = tp_cumsum / gt_count if gt_count > 0 else 0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0

        thresholds.append(conf)
        precisions.append(precision)
        recalls.append(recall)
        f1_scores.append(f1)

    return thresholds, precisions, recalls, f1_scores


def main():
    parser = argparse.ArgumentParser(
        description="Calibrate per-class confidence thresholds for optimal F1 score"
    )
    parser.add_argument(
        "--weights", required=True,
        help="Path to trained model weights (.pt)"
    )
    parser.add_argument(
        "--data", default="data.yaml",
        help="Path to data.yaml (default: data.yaml)"
    )
    parser.add_argument(
        "--device", default="cpu",
        help="Inference device (default: cpu)"
    )
    parser.add_argument(
        "--imgsz", type=int, default=640,
        help="Inference image size (default: 640)"
    )
    parser.add_argument(
        "--iou-threshold", type=float, default=0.5,
        help="IoU threshold for matching detections to GT (default: 0.5)"
    )
    parser.add_argument(
        "--output", default="scripts/output",
        help="Output directory for PR curve plots (default: scripts/output)"
    )
    args = parser.parse_args()

    weights_path = Path(args.weights)
    if not weights_path.exists():
        print(f"ERROR: Weights not found: {weights_path}")
        sys.exit(1)

    data_path = Path(args.data)
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("HAVEN PPE CONFIDENCE CALIBRATION")
    print("=" * 60)
    print(f"Weights: {weights_path}")
    print(f"Data:    {data_path}")
    print(f"Device:  {args.device}")
    print()

    # Load model
    try:
        from ultralytics import YOLO
    except ImportError:
        print("ERROR: ultralytics not installed. Run: pip install ultralytics")
        sys.exit(1)

    model = YOLO(str(weights_path))

    # Load validation images
    val_images = load_val_images(data_path)
    print(f"Validation images: {len(val_images)}")

    if not val_images:
        print("ERROR: No validation images found.")
        sys.exit(1)

    # Run inference on validation set with low confidence to get all predictions
    print("Running inference on validation set (conf=0.01)...")

    all_matches = defaultdict(list)  # class_id -> [(confidence, is_tp)]
    all_gt_counts = defaultdict(int)

    num_classes = len(CLASS_NAMES)

    for i, img_path in enumerate(val_images):
        if (i + 1) % 100 == 0 or i == 0:
            print(f"  Processing {i + 1}/{len(val_images)}...")

        # Run inference with very low threshold
        results = model.predict(
            str(img_path),
            conf=0.01,
            iou=0.45,
            imgsz=args.imgsz,
            device=args.device,
            verbose=False,
        )

        # Extract detections
        result = results[0]
        img_h, img_w = result.orig_shape
        detections = []

        if result.boxes is not None and len(result.boxes) > 0:
            for box in result.boxes:
                xyxy = box.xyxy[0].cpu().numpy().tolist()
                conf = float(box.conf[0].cpu().numpy())
                cid = int(box.cls[0].cpu().numpy())
                detections.append({
                    "bbox": xyxy,
                    "confidence": conf,
                    "class_id": cid,
                })

        # Load ground truth
        gt_annots = load_ground_truth(img_path, num_classes)
        # Convert GT to pixel coordinates
        for gt in gt_annots:
            gt["bbox_pixel"] = norm_to_xyxy(gt["bbox_norm"], img_w, img_h)

        # Match detections to GT
        matches, gt_counts = match_detections(detections, gt_annots, args.iou_threshold)

        for cid in range(num_classes):
            all_matches[cid].extend(matches.get(cid, []))
            all_gt_counts[cid] += gt_counts.get(cid, 0)

    # Compute PR curves and optimal thresholds
    print("\n" + "=" * 60)
    print("PER-CLASS CALIBRATION RESULTS")
    print("=" * 60)

    optimal_thresholds = {}
    pr_data = {}

    for cid in range(num_classes):
        name = CLASS_NAMES[cid]
        gt_count = all_gt_counts[cid]

        if gt_count == 0:
            print(f"\n  {name} (class {cid}): NO ground truth boxes in validation set")
            optimal_thresholds[cid] = 0.45  # fallback
            continue

        thresholds, precisions, recalls, f1_scores = compute_pr_curve(
            all_matches[cid], gt_count
        )

        if not f1_scores:
            print(f"\n  {name} (class {cid}): NO detections")
            optimal_thresholds[cid] = 0.45
            continue

        best_idx = int(np.argmax(f1_scores))
        best_threshold = thresholds[best_idx]
        best_f1 = f1_scores[best_idx]
        best_precision = precisions[best_idx]
        best_recall = recalls[best_idx]

        optimal_thresholds[cid] = round(best_threshold, 3)
        pr_data[cid] = (thresholds, precisions, recalls, f1_scores)

        print(f"\n  {name} (class {cid}):")
        print(f"    GT boxes:        {gt_count}")
        print(f"    Total detections: {len(all_matches[cid])}")
        print(f"    Optimal conf:    {best_threshold:.3f}")
        print(f"    Best F1:         {best_f1:.3f}")
        print(f"    Precision @ F1:  {best_precision:.3f}")
        print(f"    Recall @ F1:     {best_recall:.3f}")

    # Plot PR curves
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, axes = plt.subplots(1, num_classes, figsize=(5 * num_classes, 5))
        if num_classes == 1:
            axes = [axes]
        fig.suptitle("Precision-Recall Curves per Class", fontsize=14)

        for cid in range(num_classes):
            ax = axes[cid]
            name = CLASS_NAMES[cid]

            if cid in pr_data:
                thresholds, precisions, recalls, f1_scores = pr_data[cid]
                ax.plot(recalls, precisions, linewidth=1.5, label="PR curve")
                best_idx = int(np.argmax(f1_scores))
                ax.scatter(
                    [recalls[best_idx]], [precisions[best_idx]],
                    color="red", s=80, zorder=5,
                    label=f"Best F1={f1_scores[best_idx]:.3f}\n(conf={thresholds[best_idx]:.3f})"
                )

            ax.set_title(f"{name}")
            ax.set_xlabel("Recall")
            ax.set_ylabel("Precision")
            ax.set_xlim([0, 1])
            ax.set_ylim([0, 1])
            ax.grid(True, alpha=0.3)
            ax.legend(fontsize=8)

        plt.tight_layout()
        pr_path = output_dir / "pr_curves_calibration.png"
        plt.savefig(pr_path, dpi=150)
        plt.close()
        print(f"\n  PR curves saved to: {pr_path}")

        # F1 vs confidence plot
        fig, axes = plt.subplots(1, num_classes, figsize=(5 * num_classes, 5))
        if num_classes == 1:
            axes = [axes]
        fig.suptitle("F1 Score vs Confidence Threshold", fontsize=14)

        for cid in range(num_classes):
            ax = axes[cid]
            name = CLASS_NAMES[cid]

            if cid in pr_data:
                thresholds, precisions, recalls, f1_scores = pr_data[cid]
                ax.plot(thresholds, f1_scores, linewidth=1.5)
                best_idx = int(np.argmax(f1_scores))
                ax.axvline(x=thresholds[best_idx], color="red", linestyle="--", alpha=0.7)
                ax.scatter([thresholds[best_idx]], [f1_scores[best_idx]], color="red", s=80, zorder=5)

            ax.set_title(f"{name}")
            ax.set_xlabel("Confidence Threshold")
            ax.set_ylabel("F1 Score")
            ax.grid(True, alpha=0.3)

        plt.tight_layout()
        f1_path = output_dir / "f1_vs_confidence.png"
        plt.savefig(f1_path, dpi=150)
        plt.close()
        print(f"  F1 curves saved to: {f1_path}")

    except ImportError:
        print("\n  WARNING: matplotlib not available, skipping plots")

    # Output config snippet
    print("\n" + "=" * 60)
    print("YAML CONFIG SNIPPET — paste into default.yaml")
    print("=" * 60)
    print()
    print("# Per-class confidence thresholds (calibrated for max F1 on val set)")
    print("per_class_confidence:")
    for cid in range(num_classes):
        name = CLASS_NAMES[cid]
        thresh = optimal_thresholds.get(cid, 0.45)
        print(f"  {cid}: {thresh:.3f}    # {name}")

    print()
    print("Calibration complete.")


if __name__ == "__main__":
    main()
