"""
Haven PPE Auto-Labeler — v5
-----------------------------
Finds every image in the Unsorted datasets that was skipped during
merge_datasets_v5.py (because its source labels had no Haven-class
annotations), runs the v4 best.pt model on them, and appends confident
predictions as pseudo-labels into Haven_trainingdata/v5_merged.

Strategy:
  - Re-scan all Unsorted images
  - Skip any already in v5_merged (by MD5 hash)
  - Batch-infer with v4 best.pt at conf=0.30, iou=0.45
  - Keep only images where at least one detection survives
  - Write YOLO label files and copy images into v5_merged splits
    (80/10/10 split applied to new batch)
  - Print updated health report

Usage (on schemhome):
    source /opt/ml/venv/bin/activate
    cd /mnt/nvme/ml/Project_Haven
    python scripts/autolabel_v5.py [--conf 0.30] [--batch 32] [--device 0]
"""

import argparse
import hashlib
import random
import shutil
from pathlib import Path

from ultralytics import YOLO

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

MODEL_PATH = Path("runs/detect/training/v4/weights/best.pt")
UNSORTED   = Path("Haven_trainingdata/Unsorted")
OUTPUT     = Path("Haven_trainingdata/v5_merged")

HAVEN_NAMES = ["Hardhat", "Safety Vest", "Gloves", "Goggles", "Boots"]
IMG_EXTS    = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

TRAIN_FRAC = 0.80
VAL_FRAC   = 0.10

DATASETS = [
    "kaggle_sh17-ppe",
    "kaggle_ppe-yolov8",
    "roboflow_ppe-monitoring",
    "hf_construction-safety",
    "hf_protective-equipment",
    "roboflow_hard-hats-20k",
    "roboflow_safety-vests",
]

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def md5(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def collect_all_images(ds_dir: Path) -> list[Path]:
    """Collect all images from a dataset regardless of layout."""
    images = []
    for p in ds_dir.rglob("*"):
        if p.suffix.lower() in IMG_EXTS and "venv" not in p.parts:
            images.append(p)
    return images


def load_existing_hashes(merged_dir: Path) -> set[str]:
    """MD5 hash every image already in v5_merged to skip duplicates."""
    print("Hashing existing v5_merged images (this may take a moment)...")
    hashes = set()
    for split in ["train", "val", "test"]:
        img_dir = merged_dir / split / "images"
        if not img_dir.exists():
            continue
        imgs = list(img_dir.iterdir())
        for i, img in enumerate(imgs):
            if img.suffix.lower() in IMG_EXTS:
                hashes.add(md5(img))
            if (i + 1) % 5000 == 0:
                print(f"  ...{i+1}/{len(imgs)} hashed in {split}")
    print(f"  {len(hashes):,} existing images indexed.")
    return hashes


def current_class_counts(merged_dir: Path) -> dict[int, int]:
    counts = {i: 0 for i in range(5)}
    for split in ["train", "val", "test"]:
        lbl_dir = merged_dir / split / "labels"
        if not lbl_dir.exists():
            continue
        for lbl in lbl_dir.iterdir():
            if lbl.suffix != ".txt":
                continue
            for line in lbl.read_text().splitlines():
                line = line.strip()
                if line:
                    counts[int(line.split()[0])] += 1
    return counts


def write_label(path: Path, results_boxes) -> bool:
    """Write YOLO label file from ultralytics Boxes. Returns True if non-empty."""
    lines = []
    for box in results_boxes:
        cls  = int(box.cls[0])
        xywhn = box.xywhn[0].tolist()
        lines.append(f"{cls} {xywhn[0]:.6f} {xywhn[1]:.6f} {xywhn[2]:.6f} {xywhn[3]:.6f}")
    if not lines:
        return False
    path.write_text("\n".join(lines) + "\n")
    return True


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Haven auto-labeler v5")
    parser.add_argument("--conf",   type=float, default=0.30, help="Detection confidence threshold")
    parser.add_argument("--device", type=str,   default="0",  help="Device (0 for GPU)")
    args = parser.parse_args()

    print("=" * 60)
    print(f"Haven Auto-Labeler v5  (conf={args.conf})")
    print("=" * 60)

    # -- 1. Load model -------------------------------------------------------
    model = YOLO(str(MODEL_PATH))

    # -- 2. Index what's already merged --------------------------------------
    existing_hashes = load_existing_hashes(OUTPUT)

    # -- 3. Collect candidate images -----------------------------------------
    print("\nScanning Unsorted datasets for unlabeled images...")
    candidates: list[tuple[str, Path]] = []  # (ds_name, img_path)
    for ds_name in DATASETS:
        ds_dir = UNSORTED / ds_name
        if not ds_dir.exists():
            print(f"  WARN: {ds_name} not found, skipping")
            continue
        imgs = collect_all_images(ds_dir)
        new_count = 0
        for img in imgs:
            if md5(img) not in existing_hashes:
                candidates.append((ds_name, img))
                new_count += 1
        print(f"  {ds_name}: {new_count:,} new images to label")

    total = len(candidates)
    print(f"\nTotal candidates: {total:,}")
    if total == 0:
        print("Nothing to label. Exiting.")
        return

    # -- 4. Run inference one image at a time (stream=True avoids OOM) --------
    print(f"\nRunning inference with {MODEL_PATH} ...")
    labeled_pairs: list[tuple[str, Path, list]] = []  # (ds_name, img_path, boxes)
    no_detections = 0
    LOG_EVERY = 500

    for i, (ds_name, img_path) in enumerate(candidates):
        results = model.predict(
            source=str(img_path),
            conf=args.conf,
            iou=0.45,
            device=args.device,
            verbose=False,
            stream=False,
        )
        result = results[0]
        if result.boxes is None or len(result.boxes) == 0:
            no_detections += 1
        else:
            labeled_pairs.append((ds_name, img_path, result.boxes))

        if (i + 1) % LOG_EVERY == 0:
            print(f"  [{i+1:>6}/{total}]  with detections: {len(labeled_pairs):,}  no detections: {no_detections:,}")

    print(f"\n  Inference complete.")
    print(f"  Images with detections : {len(labeled_pairs):,}")
    print(f"  Images with no detections: {no_detections:,}")

    if not labeled_pairs:
        print("No new detections found. Exiting.")
        return

    # -- 5. Assign splits ----------------------------------------------------
    random.seed(99)
    random.shuffle(labeled_pairs)
    n = len(labeled_pairs)
    n_train = int(n * TRAIN_FRAC)
    n_val   = int(n * VAL_FRAC)

    split_map = (
        [("train", item) for item in labeled_pairs[:n_train]] +
        [("val",   item) for item in labeled_pairs[n_train:n_train + n_val]] +
        [("test",  item) for item in labeled_pairs[n_train + n_val:]]
    )

    print(f"\n  Split → train: {n_train}  val: {n_val}  test: {n - n_train - n_val}")

    # -- 6. Write into v5_merged ---------------------------------------------
    print(f"\nAppending to {OUTPUT} ...")
    new_class_counts = {i: 0 for i in range(5)}

    for split, (ds_name, img_path, boxes) in split_map:
        img_out = OUTPUT / split / "images"
        lbl_out = OUTPUT / split / "labels"
        img_out.mkdir(parents=True, exist_ok=True)
        lbl_out.mkdir(parents=True, exist_ok=True)

        safe_source = ds_name.replace("-", "_")
        stem = f"auto__{safe_source}__{img_path.stem}"
        dst_img = img_out / (stem + img_path.suffix)
        dst_lbl = lbl_out / (stem + ".txt")

        shutil.copy2(img_path, dst_img)
        if write_label(dst_lbl, boxes):
            for box in boxes:
                new_class_counts[int(box.cls[0])] += 1

    # -- 7. Health report ----------------------------------------------------
    prior = current_class_counts(OUTPUT)
    # prior includes the ones we just wrote, so subtract new
    pre = {k: prior[k] - new_class_counts[k] for k in range(5)}

    print("\n" + "=" * 60)
    print("UPDATED DATASET HEALTH REPORT")
    print("=" * 60)
    print(f"  {'Class':<18} {'Before':>10} {'Added':>10} {'Total':>10}")
    print("  " + "-" * 52)
    for i, name in enumerate(HAVEN_NAMES):
        print(f"  {name:<18} {pre[i]:>10,} {new_class_counts[i]:>10,} {prior[i]:>10,}")
    print("  " + "-" * 52)
    print(f"  {'TOTAL':<18} {sum(pre.values()):>10,} {sum(new_class_counts.values()):>10,} {sum(prior.values()):>10,}")

    # Count total images per split
    print("\n  Split sizes after append:")
    for split in ["train", "val", "test"]:
        img_dir = OUTPUT / split / "images"
        count = sum(1 for p in img_dir.iterdir() if p.suffix.lower() in IMG_EXTS) if img_dir.exists() else 0
        print(f"    {split}: {count:,}")

    print(f"\nDone! Auto-labeled dataset appended to {OUTPUT}")
    print("=" * 60)


if __name__ == "__main__":
    main()
