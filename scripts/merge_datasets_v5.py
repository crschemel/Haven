"""
Haven PPE Dataset Merger — v5
------------------------------
Remaps all 7 unsorted datasets to Haven's 5-class schema and merges them
with the existing Sorted dataset into a new Haven_trainingdata/v5_merged/
directory ready for training.

Haven class schema:
    0: Hardhat
    1: Safety Vest
    2: Gloves
    3: Goggles
    4: Boots

Output split: 80% train / 10% val / 10% test

Usage (on schemhome):
    source /opt/ml/venv/bin/activate
    cd /mnt/nvme/ml/Project_Haven
    python scripts/merge_datasets_v5.py
"""

import hashlib
import random
import shutil
from pathlib import Path

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

UNSORTED = Path("Haven_trainingdata/Unsorted")
SORTED   = Path("Haven_trainingdata/Sorted")
OUTPUT   = Path("Haven_trainingdata/v5_merged")

TRAIN_FRAC = 0.80
VAL_FRAC   = 0.10
# remainder goes to test

HAVEN_NAMES = ["Hardhat", "Safety Vest", "Gloves", "Goggles", "Boots"]

IMG_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

# ---------------------------------------------------------------------------
# Per-dataset label remaps
# {source_class_id: haven_class_id}   — missing keys are dropped (skip)
# ---------------------------------------------------------------------------

REMAPS = {
    "kaggle_sh17-ppe": {
        8:  3,   # glasses    → Goggles
        9:  2,   # gloves     → Gloves
        10: 0,   # helmet     → Hardhat
        14: 4,   # shoes      → Boots
        16: 1,   # safety-vest → Safety Vest
    },
    "kaggle_ppe-yolov8": {
        1:  2,   # Gloves      → Gloves
        2:  3,   # Goggles     → Goggles
        3:  0,   # Hardhat     → Hardhat
        13: 1,   # Safety Vest → Safety Vest
        # Boots not present in this dataset
    },
    "roboflow_ppe-monitoring": {
        0:  2,   # glove    → Gloves
        1:  3,   # goggles  → Goggles
        2:  0,   # hardhat  → Hardhat
        10: 1,   # vest     → Safety Vest
    },
    "hf_construction-safety": {
        3:  2,   # gloves       → Gloves
        4:  0,   # hardhat      → Hardhat
        11: 4,   # safety shoes → Boots
        12: 1,   # safety vest  → Safety Vest
    },
    "hf_protective-equipment": {
        0:  2,   # glove   → Gloves
        1:  3,   # goggles → Goggles
        2:  0,   # helmet  → Hardhat
        9:  4,   # shoes   → Boots
    },
    "roboflow_hard-hats-20k": {
        0:  0,   # Hardhat → Hardhat
        # NO-Hardhat (1) dropped
    },
    "roboflow_safety-vests": {
        1:  1,   # Safety Vest → Safety Vest
        # NO-Safety Vest (0) dropped
    },
}

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def md5(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def remap_label_file(src: Path, remap: dict) -> list[str] | None:
    """Read a YOLO label file and return remapped lines. Returns None if no
    valid annotations remain after remapping."""
    lines_out = []
    try:
        for line in src.read_text().splitlines():
            line = line.strip()
            if not line:
                continue
            parts = line.split()
            cls = int(parts[0])
            if cls in remap:
                lines_out.append(f"{remap[cls]} " + " ".join(parts[1:]))
    except Exception as e:
        print(f"  WARN: could not read {src}: {e}")
        return None
    return lines_out if lines_out else None


def collect_pairs_split_layout(dataset_dir: Path) -> list[tuple[Path, Path]]:
    """Collect (image, label) pairs from train/valid/test sub-folder layout."""
    pairs = []
    for split_dir in ["train", "valid", "test"]:
        img_dir = dataset_dir / split_dir / "images"
        lbl_dir = dataset_dir / split_dir / "labels"
        if not img_dir.exists():
            continue
        for img in img_dir.iterdir():
            if img.suffix.lower() not in IMG_EXTS:
                continue
            lbl = lbl_dir / (img.stem + ".txt")
            if lbl.exists():
                pairs.append((img, lbl))
    return pairs


def collect_pairs_flat_layout(dataset_dir: Path) -> list[tuple[Path, Path]]:
    """Collect (image, label) pairs from flat images/ + labels/ layout."""
    pairs = []
    img_dir = dataset_dir / "images"
    lbl_dir = dataset_dir / "labels"
    if not img_dir.exists():
        return pairs
    for img in img_dir.iterdir():
        if img.suffix.lower() not in IMG_EXTS:
            continue
        lbl = lbl_dir / (img.stem + ".txt")
        if lbl.exists():
            pairs.append((img, lbl))
    return pairs


def collect_existing_sorted(sorted_dir: Path) -> list[tuple[Path, Path]]:
    """Collect all image/label pairs from the existing Sorted dataset."""
    pairs = []
    for split in ["train", "val", "test"]:
        img_dir = sorted_dir / split / "images"
        lbl_dir = sorted_dir / split / "labels"
        if not img_dir.exists():
            continue
        for img in img_dir.iterdir():
            if img.suffix.lower() not in IMG_EXTS:
                continue
            lbl = lbl_dir / (img.stem + ".txt")
            if lbl.exists():
                pairs.append((img, lbl))
    return pairs


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    print("=" * 60)
    print("Haven PPE Dataset Merger v5")
    print("=" * 60)

    all_pairs: list[tuple[str, Path, list[str]]] = []  # (source_name, img_path, remapped_lines)
    seen_hashes: set[str] = set()
    stats: dict[str, dict] = {}

    # -- 1. Existing Sorted dataset (labels are already in Haven schema) -----
    print("\n[1/2] Loading existing Sorted dataset...")
    sorted_pairs = collect_existing_sorted(SORTED)
    kept = skipped = 0
    for img, lbl in sorted_pairs:
        lines = [l.strip() for l in lbl.read_text().splitlines() if l.strip()]
        if not lines:
            skipped += 1
            continue
        h = md5(img)
        if h in seen_hashes:
            skipped += 1
            continue
        seen_hashes.add(h)
        all_pairs.append(("Sorted", img, lines))
        kept += 1
    stats["Sorted"] = {"kept": kept, "skipped": skipped}
    print(f"  Sorted: {kept} images kept, {skipped} skipped")

    # -- 2. Unsorted datasets with remapping ---------------------------------
    print("\n[2/2] Loading and remapping Unsorted datasets...")
    for ds_name, remap in REMAPS.items():
        ds_dir = UNSORTED / ds_name
        if not ds_dir.exists():
            print(f"  WARN: {ds_name} not found, skipping")
            continue

        # Detect layout
        if (ds_dir / "train").exists() or (ds_dir / "valid").exists():
            pairs = collect_pairs_split_layout(ds_dir)
        else:
            pairs = collect_pairs_flat_layout(ds_dir)

        kept = skipped = no_anno = dupes = 0
        for img, lbl in pairs:
            remapped = remap_label_file(lbl, remap)
            if remapped is None:
                no_anno += 1
                skipped += 1
                continue
            h = md5(img)
            if h in seen_hashes:
                dupes += 1
                skipped += 1
                continue
            seen_hashes.add(h)
            all_pairs.append((ds_name, img, remapped))
            kept += 1

        stats[ds_name] = {"kept": kept, "skipped": skipped, "no_anno": no_anno, "dupes": dupes}
        print(f"  {ds_name}: {kept} kept, {skipped} skipped "
              f"({no_anno} no valid annotations, {dupes} duplicates)")

    # -- 3. Shuffle and split ------------------------------------------------
    print(f"\nTotal pairs collected: {len(all_pairs)}")
    random.seed(42)
    random.shuffle(all_pairs)

    n = len(all_pairs)
    n_train = int(n * TRAIN_FRAC)
    n_val   = int(n * VAL_FRAC)

    splits = {
        "train": all_pairs[:n_train],
        "val":   all_pairs[n_train:n_train + n_val],
        "test":  all_pairs[n_train + n_val:],
    }
    for split, items in splits.items():
        print(f"  {split}: {len(items)} images")

    # -- 4. Write output -----------------------------------------------------
    print(f"\nWriting to {OUTPUT} ...")
    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)

    class_counts = {i: 0 for i in range(5)}

    for split, items in splits.items():
        img_out = OUTPUT / split / "images"
        lbl_out = OUTPUT / split / "labels"
        img_out.mkdir(parents=True, exist_ok=True)
        lbl_out.mkdir(parents=True, exist_ok=True)

        for source, img_path, lines in items:
            # Unique filename: source prefix + original stem + suffix
            safe_source = source.replace("-", "_").replace(" ", "_")
            stem = f"{safe_source}__{img_path.stem}"
            dst_img = img_out / (stem + img_path.suffix)
            dst_lbl = lbl_out / (stem + ".txt")

            shutil.copy2(img_path, dst_img)
            dst_lbl.write_text("\n".join(lines) + "\n")

            for line in lines:
                cls = int(line.split()[0])
                class_counts[cls] += 1

    # -- 5. Write data.yaml --------------------------------------------------
    yaml_content = (
        f"path: {OUTPUT.resolve()}\n"
        f"train: train/images\n"
        f"val: val/images\n"
        f"test: test/images\n"
        f"nc: 5\n"
        f"names:\n"
    )
    for name in HAVEN_NAMES:
        yaml_content += f"  - {name}\n"

    (OUTPUT / "data.yaml").write_text(yaml_content)

    # -- 6. Health report ----------------------------------------------------
    print("\n" + "=" * 60)
    print("DATASET HEALTH REPORT")
    print("=" * 60)
    print(f"{'Class':<20} {'Annotations':>12}")
    print("-" * 34)
    total_anno = 0
    for i, name in enumerate(HAVEN_NAMES):
        print(f"  {name:<18} {class_counts[i]:>12,}")
        total_anno += class_counts[i]
    print("-" * 34)
    print(f"  {'TOTAL':<18} {total_anno:>12,}")
    print(f"\n  data.yaml written → {OUTPUT / 'data.yaml'}")
    print(f"\nDone! Dataset ready at: {OUTPUT}")
    print("=" * 60)


if __name__ == "__main__":
    main()
