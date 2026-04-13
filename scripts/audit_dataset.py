"""
Haven PPE Dataset Audit Script

Reads data.yaml to find dataset paths and class names, then scans all
train/val/test splits to report:
  - Image and label counts per split
  - Class distribution (annotation counts per class)
  - Over/under-represented classes
  - Malformed or missing label files

Usage:
    python scripts/audit_dataset.py [--data data.yaml]
"""

import argparse
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

import yaml


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}


def load_data_yaml(data_yaml_path: Path) -> dict:
    """Load and validate data.yaml."""
    if not data_yaml_path.exists():
        print(f"ERROR: data.yaml not found at {data_yaml_path}")
        sys.exit(1)
    with open(data_yaml_path) as f:
        cfg = yaml.safe_load(f)
    return cfg


def get_label_path_for_image(image_path: Path) -> Path:
    """Convert an image path to its corresponding label path.

    Standard YOLO convention: images/foo.jpg -> labels/foo.txt
    """
    parts = list(image_path.parts)
    # Replace 'images' directory with 'labels'
    for i, part in enumerate(parts):
        if part == "images":
            parts[i] = "labels"
            break
    return Path(*parts).with_suffix(".txt")


def parse_label_file(label_path: Path, num_classes: int):
    """Parse a YOLO label file and return (class_counts, issues).

    Each line should be: class_id cx cy w h
    Returns:
        class_counts: Counter of class_id occurrences
        issues: list of issue strings
    """
    class_counts = Counter()
    issues = []

    if not label_path.exists():
        return class_counts, ["MISSING label file"]

    text = label_path.read_text().strip()
    if not text:
        return class_counts, ["EMPTY label file (no annotations)"]

    for line_num, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line:
            continue

        parts = line.split()
        if len(parts) != 5:
            issues.append(f"Line {line_num}: expected 5 values, got {len(parts)}: '{line}'")
            continue

        try:
            class_id = int(parts[0])
            cx, cy, w, h = float(parts[1]), float(parts[2]), float(parts[3]), float(parts[4])
        except ValueError:
            issues.append(f"Line {line_num}: non-numeric values: '{line}'")
            continue

        if class_id < 0 or class_id >= num_classes:
            issues.append(f"Line {line_num}: class_id {class_id} out of range [0, {num_classes - 1}]")
            continue

        # Check normalized coordinates are in [0, 1]
        for name, val in [("cx", cx), ("cy", cy), ("w", w), ("h", h)]:
            if val < 0.0 or val > 1.0:
                issues.append(f"Line {line_num}: {name}={val:.4f} outside [0, 1]")

        class_counts[class_id] += 1

    return class_counts, issues


def audit_split(split_name: str, images_dir: Path, num_classes: int):
    """Audit a single split (train/val/test).

    Returns:
        image_count, label_count, class_totals (Counter), all_issues (list)
    """
    if not images_dir.exists():
        return 0, 0, Counter(), [f"Directory not found: {images_dir}"]

    image_files = sorted(
        f for f in images_dir.iterdir()
        if f.is_file() and f.suffix.lower() in IMAGE_EXTENSIONS
    )
    image_count = len(image_files)

    class_totals = Counter()
    all_issues = []
    label_count = 0

    for img_path in image_files:
        lbl_path = get_label_path_for_image(img_path)
        counts, issues = parse_label_file(lbl_path, num_classes)
        class_totals += counts
        if lbl_path.exists():
            label_count += 1
        for issue in issues:
            all_issues.append(f"  {lbl_path.name}: {issue}")

    return image_count, label_count, class_totals, all_issues


def print_table(headers, rows, col_widths=None):
    """Print a simple ASCII table."""
    if col_widths is None:
        col_widths = []
        for i, h in enumerate(headers):
            max_w = len(str(h))
            for row in rows:
                max_w = max(max_w, len(str(row[i])))
            col_widths.append(max_w + 2)

    header_line = "".join(str(h).ljust(w) for h, w in zip(headers, col_widths))
    sep = "-" * len(header_line)
    print(sep)
    print(header_line)
    print(sep)
    for row in rows:
        print("".join(str(v).ljust(w) for v, w in zip(row, col_widths)))
    print(sep)


def main():
    parser = argparse.ArgumentParser(
        description="Audit Haven PPE dataset: count images, labels, class distribution, flag issues"
    )
    parser.add_argument(
        "--data", default="data.yaml",
        help="Path to data.yaml (default: data.yaml)"
    )
    args = parser.parse_args()

    data_path = Path(args.data)
    cfg = load_data_yaml(data_path)

    base_dir = Path(cfg.get("path", "."))
    class_names = cfg.get("names", [])
    num_classes = cfg.get("nc", len(class_names))

    splits = {}
    for split_key in ["train", "val", "test"]:
        rel = cfg.get(split_key)
        if rel:
            splits[split_key] = base_dir / rel

    print("=" * 70)
    print("HAVEN PPE DATASET AUDIT")
    print("=" * 70)
    print(f"Data config:  {data_path}")
    print(f"Base dir:     {base_dir}")
    print(f"Classes ({num_classes}): {', '.join(class_names)}")
    print()

    # --- Per-split summary ---
    all_class_totals = Counter()
    total_images = 0
    total_labels = 0
    total_issues = []

    split_rows = []
    for split_name, images_dir in splits.items():
        img_count, lbl_count, class_counts, issues = audit_split(
            split_name, images_dir, num_classes
        )
        split_rows.append([split_name, img_count, lbl_count, img_count - lbl_count, len(issues)])
        all_class_totals += class_counts
        total_images += img_count
        total_labels += lbl_count
        total_issues.extend([(split_name, iss) for iss in issues])

    split_rows.append(["TOTAL", total_images, total_labels, total_images - total_labels, len(total_issues)])

    print("SPLIT SUMMARY")
    print_table(
        ["Split", "Images", "Labels", "Missing Labels", "Issues"],
        split_rows,
    )
    print()

    # --- Class distribution ---
    print("CLASS DISTRIBUTION (total annotations across all splits)")
    total_annotations = sum(all_class_totals.values())
    class_rows = []
    for cid in range(num_classes):
        name = class_names[cid] if cid < len(class_names) else f"class_{cid}"
        count = all_class_totals.get(cid, 0)
        pct = (count / total_annotations * 100) if total_annotations > 0 else 0
        class_rows.append([cid, name, count, f"{pct:.1f}%"])

    print_table(
        ["ID", "Class", "Count", "Fraction"],
        class_rows,
    )

    # Flag imbalance
    if total_annotations > 0:
        counts = [all_class_totals.get(i, 0) for i in range(num_classes)]
        mean_count = total_annotations / num_classes
        print()
        print("BALANCE ANALYSIS")
        for cid in range(num_classes):
            name = class_names[cid] if cid < len(class_names) else f"class_{cid}"
            c = counts[cid]
            ratio = c / mean_count if mean_count > 0 else 0
            if ratio < 0.5:
                print(f"  [UNDER-REPRESENTED] {name}: {c} annotations ({ratio:.2f}x mean)")
            elif ratio > 2.0:
                print(f"  [OVER-REPRESENTED]  {name}: {c} annotations ({ratio:.2f}x mean)")
            else:
                print(f"  [OK]                {name}: {c} annotations ({ratio:.2f}x mean)")

    # --- Issues ---
    print()
    if total_issues:
        print(f"ISSUES FOUND ({len(total_issues)} total)")
        # Show up to 20 issues
        shown = total_issues[:20]
        for split_name, issue in shown:
            print(f"  [{split_name}] {issue}")
        if len(total_issues) > 20:
            print(f"  ... and {len(total_issues) - 20} more issues")
    else:
        print("NO ISSUES FOUND — all label files are well-formed.")

    print()
    print("Audit complete.")


if __name__ == "__main__":
    main()
