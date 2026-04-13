"""
Master Dataset Downloader & Merger for Haven PPE Detection
===========================================================
Downloads PPE datasets from Roboflow, Kaggle, HuggingFace, Ultralytics,
and GitHub. Remaps all class labels to Haven's 5-class schema, deduplicates
images via perceptual hashing, and merges into a unified train/val/test split.

Haven classes:  0=Hardhat, 1=Safety Vest, 2=Gloves, 3=Goggles, 4=Boots

Usage:
    python scripts/download_all_datasets.py [--skip-download] [--skip-merge] [--skip-dedup]

Install:
    pip install -r requirements_data.txt
"""

import argparse
import hashlib
import json
import os
import platform
import random
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

try:
    from tqdm import tqdm
except ImportError:
    def tqdm(iterable, **kwargs):
        return iterable

try:
    from PIL import Image
    import imagehash
    HAS_IMAGEHASH = True
except ImportError:
    HAS_IMAGEHASH = False

# ---------------------------------------------------------------------------
# Haven class schema
# ---------------------------------------------------------------------------
HAVEN_CLASSES = {0: "Hardhat", 1: "Safety Vest", 2: "Gloves", 3: "Goggles", 4: "Boots"}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

# ---------------------------------------------------------------------------
# NEW datasets (beyond what download_datasets.py already has)
# ---------------------------------------------------------------------------
# Each entry defines:
#   source, how to download, class_map (original_name -> haven_class_id)
#   class_map value of None means skip that class.

EXTRA_DATASETS = {
    # ── Roboflow Universe ──────────────────────────────────────────
    "rf-workplace-safety-siabar": {
        "source": "roboflow",
        "workspace": "siabar",
        "project": "ppe-dataset-for-workplace-safety",
        "version": 1,
        "format": "yolov8",
        "description": "SiaBar PPE Workplace Safety — Boots, Helmet, Glove, Glass, Vest, Mask, Ear-protection, Person",
        "url": "https://universe.roboflow.com/siabar/ppe-dataset-for-workplace-safety",
        "license": "CC BY 4.0",
        "class_map": {
            "Boots": 4, "boots": 4,
            "Helmet": 0, "helmet": 0,
            "Glove": 2, "glove": 2, "Gloves": 2, "gloves": 2,
            "Glass": 3, "glass": 3, "Goggles": 3, "goggles": 3,
            "Vest": 1, "vest": 1,
            # Skip these
            "Mask": None, "mask": None,
            "Ear-protection": None, "ear-protection": None,
            "Person": None, "person": None,
        },
    },
    "rf-ppes-kaxsi": {
        "source": "roboflow",
        "workspace": "personal-protective-equipment",
        "project": "ppes-kaxsi",
        "version": 7,
        "format": "yolov8",
        "description": "PPEs dataset ~11,978 images — glove, goggles, helmet, mask, shoes + negatives",
        "url": "https://universe.roboflow.com/personal-protective-equipment/ppes-kaxsi",
        "license": "CC BY 4.0",
        "class_map": {
            "glove": 2, "Glove": 2,
            "goggles": 3, "Goggles": 3,
            "helmet": 0, "Helmet": 0,
            "shoes": 4, "Shoes": 4,
            # Skip negatives and mask
            "mask": None, "Mask": None,
            "no_glove": None, "no_goggles": None, "no_helmet": None,
            "no_mask": None, "no_shoes": None,
        },
    },
    "rf-ppe-combined": {
        "source": "roboflow",
        "workspace": "roboflow-universe-projects",
        "project": "personal-protective-equipment-combined-model",
        "version": 1,
        "format": "yolov8",
        "description": "Roboflow Combined PPE Model — multi-class PPE",
        "url": "https://universe.roboflow.com/roboflow-universe-projects/personal-protective-equipment-combined-model",
        "license": "CC BY 4.0",
        "class_map": {
            "helmet": 0, "Helmet": 0, "Hardhat": 0, "hardhat": 0,
            "vest": 1, "Vest": 1, "safety-vest": 1, "Safety Vest": 1, "Safety-Vest": 1,
            "gloves": 2, "Gloves": 2, "glove": 2,
            "goggles": 3, "Goggles": 3,
            "boots": 4, "Boots": 4, "shoes": 4, "Shoes": 4,
            "mask": None, "Mask": None,
            "no-helmet": None, "no-vest": None, "no-mask": None,
            "person": None, "Person": None,
        },
    },

    # ── Kaggle ─────────────────────────────────────────────────────
    "kg-ppe-kit-construction": {
        "source": "kaggle",
        "dataset": "ketakichalke/ppe-kit-detection-construction-site-workers",
        "description": "PPE Kit Detection — construction workers, helmet/vest/gloves/boots/goggles",
        "url": "https://www.kaggle.com/datasets/ketakichalke/ppe-kit-detection-construction-site-workers",
        "license": "CC0 Public Domain",
        "class_map": {
            "helmet": 0, "Helmet": 0, "Hardhat": 0, "hardhat": 0,
            "vest": 1, "Vest": 1, "safety_vest": 1, "Safety Vest": 1,
            "gloves": 2, "Gloves": 2, "glove": 2,
            "goggles": 3, "Goggles": 3, "googles": 3,
            "boots": 4, "Boots": 4, "shoes": 4,
            "no_helmet": None, "no_vest": None, "no_gloves": None,
            "no_goggles": None, "no_googles": None, "no_boots": None,
            "person": None, "Person": None, "mask": None, "no_mask": None,
        },
    },
    "kg-safety-vests": {
        "source": "kaggle",
        "dataset": "adilshamim8/safety-vests-detection-dataset",
        "description": "Safety Vests Detection — vest-focused dataset",
        "url": "https://www.kaggle.com/datasets/adilshamim8/safety-vests-detection-dataset",
        "license": "CC0 Public Domain",
        "class_map": {
            "vest": 1, "Vest": 1, "safety_vest": 1, "Safety-Vest": 1,
            "safety vest": 1, "Safety Vest": 1,
            "person": None, "Person": None, "worker": None,
            "no-vest": None, "no_vest": None,
        },
    },

    # ── HuggingFace ────────────────────────────────────────────────
    "hf-hard-hat-detection": {
        "source": "huggingface",
        "repo": "keremberke/hard-hat-detection",
        "subset": "full",
        "description": "Hard Hat Detection ~19,745 images — hardhat, no-hardhat",
        "url": "https://huggingface.co/datasets/keremberke/hard-hat-detection",
        "license": "CC BY 4.0",
        "class_map": {
            "hardhat": 0, "Hardhat": 0, "helmet": 0,
            "no-hardhat": None, "head": None,
        },
    },

    # ── Ultralytics Built-in ───────────────────────────────────────
    "ultralytics-construction-ppe": {
        "source": "ultralytics",
        "yaml_name": "construction-ppe.yaml",
        "description": "Ultralytics Construction-PPE — 1,275 images, helmet/vest/gloves/boots/goggles + negatives",
        "url": "https://docs.ultralytics.com/datasets/detect/construction-ppe/",
        "license": "AGPL-3.0",
        "class_map": {
            "helmet": 0, "Helmet": 0,
            "vest": 1, "Vest": 1,
            "gloves": 2, "Gloves": 2,
            "boots": 4, "Boots": 4,
            "goggles": 3, "Goggles": 3, "googles": 3,
            "no_helmet": None, "no_vest": None, "no_gloves": None,
            "no_boots": None, "no_goggles": None, "no_googles": None,
            "person": None, "Person": None,
        },
    },

    # ── GitHub ─────────────────────────────────────────────────────
    "gh-pictor-ppe": {
        "source": "github",
        "repo_url": "https://github.com/ciber-lab/pictor-ppe",
        "description": "Pictor-PPE — 1,472 images, worker/hat/vest",
        "url": "https://github.com/ciber-lab/pictor-ppe",
        "license": "MIT",
        "class_map": {
            "hat": 0, "Hat": 0,
            "vest": 1, "Vest": 1,
            "worker": None, "Worker": None,
        },
    },
}


# ---------------------------------------------------------------------------
# Utility functions
# ---------------------------------------------------------------------------

def count_images(folder: Path) -> int:
    if not folder.exists():
        return 0
    return sum(1 for f in folder.rglob("*") if f.suffix.lower() in IMAGE_EXTENSIONS)


def is_downloaded(folder: Path) -> bool:
    return folder.exists() and count_images(folder) > 0


def ensure_dir(p: Path) -> Path:
    p.mkdir(parents=True, exist_ok=True)
    return p


def read_yolo_class_names(dataset_dir: Path) -> dict:
    """Try to read class names from data.yaml or classes.txt in a dataset folder."""
    # Try data.yaml
    for yaml_name in ["data.yaml", "dataset.yaml"]:
        yaml_path = dataset_dir / yaml_name
        if yaml_path.exists():
            try:
                import yaml
                with open(yaml_path) as f:
                    cfg = yaml.safe_load(f)
                names = cfg.get("names", {})
                if isinstance(names, list):
                    return {i: n for i, n in enumerate(names)}
                return names
            except Exception:
                pass

    # Try classes.txt
    for sub in ["", "train", "train/labels", "labels"]:
        classes_path = dataset_dir / sub / "classes.txt" if sub else dataset_dir / "classes.txt"
        if classes_path.exists():
            names = {}
            for i, line in enumerate(classes_path.read_text().strip().splitlines()):
                names[i] = line.strip()
            return names

    return {}


def remap_labels(label_file: Path, original_names: dict, class_map: dict, output_file: Path):
    """Read a YOLO label file and remap class IDs. Returns count of kept annotations."""
    if not label_file.exists():
        # Write empty label file (background / negative image)
        output_file.write_text("")
        return 0

    lines = label_file.read_text().strip().splitlines()
    kept = []
    for line in lines:
        parts = line.strip().split()
        if len(parts) < 5:
            continue
        orig_cls = int(parts[0])
        orig_name = original_names.get(orig_cls, str(orig_cls))

        # Look up in class_map
        new_cls = class_map.get(orig_name)
        if new_cls is None:
            # Try by index as string
            new_cls = class_map.get(str(orig_cls))
        if new_cls is None:
            # Try case variations
            for k, v in class_map.items():
                if k.lower() == orig_name.lower():
                    new_cls = v
                    break
        if new_cls is not None:
            kept.append(f"{new_cls} {' '.join(parts[1:])}")

    output_file.write_text("\n".join(kept) + ("\n" if kept else ""))
    return len(kept)


def compute_phash(img_path: Path, hash_size: int = 8):
    """Compute perceptual hash of an image."""
    if not HAS_IMAGEHASH:
        return None
    try:
        img = Image.open(img_path).convert("RGB")
        return str(imagehash.phash(img, hash_size=hash_size))
    except Exception:
        return None


def compute_file_hash(path: Path) -> str:
    """Quick MD5 of first 64KB for fast dedup."""
    h = hashlib.md5()
    with open(path, "rb") as f:
        h.update(f.read(65536))
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Downloaders
# ---------------------------------------------------------------------------

def download_roboflow(name: str, config: dict, raw_dir: Path) -> Path:
    target = raw_dir / f"rf_{name}"
    if is_downloaded(target):
        print(f"  [CACHED] {target.name} ({count_images(target)} images)")
        return target

    ensure_dir(target)
    rf_key = os.environ.get("ROBOFLOW_API_KEY", "")
    if not rf_key:
        print("  [SKIP] ROBOFLOW_API_KEY not set")
        return target

    try:
        from roboflow import Roboflow
        rf = Roboflow(api_key=rf_key)
        project = rf.workspace(config["workspace"]).project(config["project"])
        version = project.version(config["version"])
        version.download(config["format"], location=str(target))
        print(f"  [OK] Downloaded {count_images(target)} images")
    except Exception as e:
        print(f"  [ERROR] {e}")
    return target


def download_kaggle(name: str, config: dict, raw_dir: Path) -> Path:
    target = raw_dir / f"kg_{name}"
    if is_downloaded(target):
        print(f"  [CACHED] {target.name} ({count_images(target)} images)")
        return target

    ensure_dir(target)
    try:
        from kaggle.api.kaggle_api_extended import KaggleApi
        api = KaggleApi()
        api.authenticate()
        api.dataset_download_files(config["dataset"], path=str(target), unzip=True)
        print(f"  [OK] Downloaded {count_images(target)} images")
    except Exception as e:
        print(f"  [ERROR] {e}")
    return target


def download_huggingface(name: str, config: dict, raw_dir: Path) -> Path:
    target = raw_dir / f"hf_{name}"
    if is_downloaded(target):
        print(f"  [CACHED] {target.name} ({count_images(target)} images)")
        return target

    ensure_dir(target)
    try:
        from datasets import load_dataset

        print(f"  Loading {config['repo']} from HuggingFace...")
        ds = load_dataset(config["repo"], name=config.get("subset", "full"))
        features = ds[list(ds.keys())[0]].features
        class_names = features["objects"].feature["category"].names

        # Write class names
        data_yaml = target / "data.yaml"
        with open(data_yaml, "w") as f:
            f.write(f"nc: {len(class_names)}\nnames: {class_names}\n")

        total = 0
        for split_name, split_data in ds.items():
            img_dir = ensure_dir(target / split_name / "images")
            lbl_dir = ensure_dir(target / split_name / "labels")

            for idx, example in enumerate(tqdm(split_data, desc=f"  {split_name}", leave=False)):
                image = example["image"]
                img_w, img_h = image.size
                fname = f"{split_name}_{idx:06d}.jpg"
                image.save(str(img_dir / fname), "JPEG")

                objects = example["objects"]
                label_lines = []
                for bbox, cat in zip(objects["bbox"], objects["category"]):
                    x_min, y_min, x_max, y_max = bbox
                    cx = ((x_min + x_max) / 2) / img_w
                    cy = ((y_min + y_max) / 2) / img_h
                    w = (x_max - x_min) / img_w
                    h = (y_max - y_min) / img_h
                    label_lines.append(f"{cat} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}")

                lbl_path = lbl_dir / fname.replace(".jpg", ".txt")
                lbl_path.write_text("\n".join(label_lines))
                total += 1

        print(f"  [OK] Downloaded {total} images")
    except Exception as e:
        print(f"  [ERROR] {e}")
    return target


def download_ultralytics(name: str, config: dict, raw_dir: Path) -> Path:
    """Use ultralytics to auto-download a built-in dataset."""
    target = raw_dir / f"ul_{name}"
    if is_downloaded(target):
        print(f"  [CACHED] {target.name} ({count_images(target)} images)")
        return target

    ensure_dir(target)
    try:
        # Ultralytics auto-downloads when you reference the yaml
        from ultralytics import YOLO
        from ultralytics.data.utils import check_det_dataset

        yaml_name = config["yaml_name"]
        print(f"  Downloading via ultralytics ({yaml_name})...")
        data_dict = check_det_dataset(yaml_name)

        # Copy the downloaded data to our target
        src_path = Path(data_dict.get("path", ""))
        if src_path.exists():
            shutil.copytree(src_path, target, dirs_exist_ok=True)
            print(f"  [OK] Downloaded {count_images(target)} images")
        else:
            print(f"  [WARN] Dataset downloaded but path not found: {src_path}")
    except Exception as e:
        print(f"  [ERROR] {e}")
    return target


def download_github(name: str, config: dict, raw_dir: Path) -> Path:
    """Clone a GitHub repository."""
    target = raw_dir / f"gh_{name}"
    if is_downloaded(target):
        print(f"  [CACHED] {target.name} ({count_images(target)} images)")
        return target

    ensure_dir(target)
    try:
        repo_url = config["repo_url"]
        print(f"  Cloning {repo_url}...")
        subprocess.run(
            ["git", "clone", "--depth", "1", repo_url, str(target)],
            check=True, capture_output=True, text=True,
        )
        print(f"  [OK] Cloned {count_images(target)} images")
    except Exception as e:
        print(f"  [ERROR] {e}")
    return target


DOWNLOADERS = {
    "roboflow": download_roboflow,
    "kaggle": download_kaggle,
    "huggingface": download_huggingface,
    "ultralytics": download_ultralytics,
    "github": download_github,
}


# ---------------------------------------------------------------------------
# Find image/label pairs in a downloaded dataset
# ---------------------------------------------------------------------------

def find_image_label_pairs(dataset_dir: Path) -> list:
    """
    Find all (image_path, label_path) pairs in a dataset directory.
    Handles common layouts: images/labels side-by-side, or nested train/val/test splits.
    """
    pairs = []
    # Gather all images
    all_images = sorted(dataset_dir.rglob("*"))
    all_images = [p for p in all_images if p.suffix.lower() in IMAGE_EXTENSIONS]

    for img_path in all_images:
        # Skip thumbnails, hidden files
        if any(part.startswith(".") for part in img_path.parts):
            continue

        # Try to find corresponding label
        label_path = None
        stem = img_path.stem

        # Strategy 1: images/ -> labels/ parallel directory
        if "images" in img_path.parts:
            lbl_candidate = Path(str(img_path).replace("/images/", "/labels/").replace("\\images\\", "\\labels\\"))
            lbl_candidate = lbl_candidate.with_suffix(".txt")
            if lbl_candidate.exists():
                label_path = lbl_candidate

        # Strategy 2: Same directory
        if label_path is None:
            lbl_candidate = img_path.with_suffix(".txt")
            if lbl_candidate.exists():
                label_path = lbl_candidate

        # Strategy 3: labels/ subdirectory
        if label_path is None:
            lbl_candidate = img_path.parent / "labels" / (stem + ".txt")
            if lbl_candidate.exists():
                label_path = lbl_candidate

        pairs.append((img_path, label_path))

    return pairs


# ---------------------------------------------------------------------------
# Merge pipeline
# ---------------------------------------------------------------------------

def merge_datasets(raw_dir: Path, merged_dir: Path, sources_manifest: dict, skip_dedup: bool = False):
    """
    Merge all downloaded + remapped datasets into a single train/val/test split.
    """
    print("\n" + "=" * 60)
    print("MERGING DATASETS")
    print("=" * 60)

    # Collect all image/label pairs across datasets
    all_pairs = []  # (image_path, label_path, dataset_name)

    for ds_name, ds_config in EXTRA_DATASETS.items():
        source = ds_config["source"]
        prefix_map = {"roboflow": "rf", "kaggle": "kg", "huggingface": "hf",
                       "ultralytics": "ul", "github": "gh"}
        prefix = prefix_map.get(source, source[:2])
        ds_dir = raw_dir / f"{prefix}_{ds_name}"

        if not ds_dir.exists() or count_images(ds_dir) == 0:
            continue

        class_map = ds_config.get("class_map", {})
        original_names = read_yolo_class_names(ds_dir)

        pairs = find_image_label_pairs(ds_dir)
        print(f"  {ds_name}: {len(pairs)} image/label pairs found")

        # Remap labels to a temporary directory
        remap_dir = ensure_dir(raw_dir / "_remapped" / ds_name)
        remap_img_dir = ensure_dir(remap_dir / "images")
        remap_lbl_dir = ensure_dir(remap_dir / "labels")

        for img_path, lbl_path in tqdm(pairs, desc=f"  Remapping {ds_name}", leave=False):
            # Unique name to avoid collisions
            unique_name = f"{ds_name}_{img_path.stem}"
            new_img = remap_img_dir / f"{unique_name}{img_path.suffix.lower()}"
            new_lbl = remap_lbl_dir / f"{unique_name}.txt"

            # Copy image
            if not new_img.exists():
                shutil.copy2(img_path, new_img)

            # Remap label
            if lbl_path and lbl_path.exists():
                remap_labels(lbl_path, original_names, class_map, new_lbl)
            else:
                new_lbl.write_text("")

            all_pairs.append((new_img, new_lbl, ds_name))

    print(f"\n  Total pairs before dedup: {len(all_pairs)}")

    # ── Deduplication ──
    if not skip_dedup and HAS_IMAGEHASH and all_pairs:
        print("\n  Deduplicating via perceptual hash...")
        seen_hashes = set()
        unique_pairs = []
        dup_count = 0

        for img_path, lbl_path, ds in tqdm(all_pairs, desc="  Dedup", leave=False):
            h = compute_phash(img_path)
            if h is None:
                # Fallback to file hash
                h = compute_file_hash(img_path)
            if h in seen_hashes:
                dup_count += 1
                continue
            seen_hashes.add(h)
            unique_pairs.append((img_path, lbl_path, ds))

        print(f"  Removed {dup_count} duplicates, {len(unique_pairs)} unique images remain")
        all_pairs = unique_pairs
    elif not HAS_IMAGEHASH:
        print("  [WARN] imagehash not installed — skipping perceptual dedup")

    # ── Split into train/val/test ──
    random.seed(42)
    random.shuffle(all_pairs)

    n = len(all_pairs)
    n_train = int(n * 0.8)
    n_val = int(n * 0.1)

    splits = {
        "train": all_pairs[:n_train],
        "val": all_pairs[n_train:n_train + n_val],
        "test": all_pairs[n_train + n_val:],
    }

    # ── Write merged dataset ──
    for split_name, split_pairs in splits.items():
        img_dir = ensure_dir(merged_dir / split_name / "images")
        lbl_dir = ensure_dir(merged_dir / split_name / "labels")

        for img_path, lbl_path, ds in tqdm(split_pairs, desc=f"  Writing {split_name}", leave=False):
            shutil.copy2(img_path, img_dir / img_path.name)
            if lbl_path and lbl_path.exists():
                shutil.copy2(lbl_path, lbl_dir / lbl_path.with_suffix(".txt").name)

    # ── Write data.yaml ──
    data_yaml = merged_dir / "data.yaml"
    data_yaml.write_text(
        f"# Haven PPE Detection — Merged Dataset\n"
        f"# Generated: {datetime.now(timezone.utc).isoformat()}\n"
        f"path: {merged_dir.as_posix()}\n"
        f"train: train/images\n"
        f"val: val/images\n"
        f"test: test/images\n\n"
        f"nc: 5\n"
        f"names:\n"
        f"  0: Hardhat\n"
        f"  1: Safety Vest\n"
        f"  2: Gloves\n"
        f"  3: Goggles\n"
        f"  4: Boots\n"
    )

    # ── Statistics ──
    print("\n" + "=" * 60)
    print("MERGED DATASET STATISTICS")
    print("=" * 60)

    class_counts = defaultdict(int)
    total_annotations = 0

    for split_name, split_pairs in splits.items():
        split_img_count = len(split_pairs)
        split_ann_count = 0
        split_class_counts = defaultdict(int)

        lbl_dir = merged_dir / split_name / "labels"
        if lbl_dir.exists():
            for lbl_file in lbl_dir.glob("*.txt"):
                for line in lbl_file.read_text().strip().splitlines():
                    parts = line.strip().split()
                    if len(parts) >= 5:
                        cls_id = int(parts[0])
                        split_class_counts[cls_id] += 1
                        class_counts[cls_id] += 1
                        split_ann_count += 1
                        total_annotations += 1

        print(f"\n  {split_name}: {split_img_count} images, {split_ann_count} annotations")
        for cls_id in sorted(split_class_counts.keys()):
            print(f"    {HAVEN_CLASSES.get(cls_id, '?')}: {split_class_counts[cls_id]}")

    print(f"\n  TOTAL: {len(all_pairs)} images, {total_annotations} annotations")
    for cls_id in sorted(class_counts.keys()):
        print(f"    {HAVEN_CLASSES.get(cls_id, '?')}: {class_counts[cls_id]}")

    return {
        "total_images": len(all_pairs),
        "total_annotations": total_annotations,
        "class_counts": dict(class_counts),
        "splits": {s: len(p) for s, p in splits.items()},
    }


# ---------------------------------------------------------------------------
# Sources manifest
# ---------------------------------------------------------------------------

def update_sources_manifest(datasets_dir: Path, raw_dir: Path):
    """Write datasets/sources.json tracking provenance."""
    manifest_path = datasets_dir / "sources.json"
    manifest = {}

    if manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text())
        except Exception:
            pass

    for ds_name, ds_config in EXTRA_DATASETS.items():
        source = ds_config["source"]
        prefix_map = {"roboflow": "rf", "kaggle": "kg", "huggingface": "hf",
                       "ultralytics": "ul", "github": "gh"}
        prefix = prefix_map.get(source, source[:2])
        ds_dir = raw_dir / f"{prefix}_{ds_name}"

        manifest[ds_name] = {
            "source": source,
            "url": ds_config.get("url", ""),
            "description": ds_config.get("description", ""),
            "license": ds_config.get("license", "Unknown"),
            "downloaded": ds_dir.exists() and count_images(ds_dir) > 0,
            "image_count": count_images(ds_dir),
            "downloaded_at": datetime.now(timezone.utc).isoformat() if ds_dir.exists() else None,
            "haven_classes_mapped": [
                HAVEN_CLASSES[v] for v in set(ds_config.get("class_map", {}).values()) if v is not None
            ],
        }

    manifest_path.write_text(json.dumps(manifest, indent=2))
    print(f"\nSources manifest written to {manifest_path}")
    return manifest


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Download, remap & merge PPE datasets for Haven")
    parser.add_argument("--skip-download", action="store_true", help="Skip downloading, just merge")
    parser.add_argument("--skip-merge", action="store_true", help="Skip merging, just download")
    parser.add_argument("--skip-dedup", action="store_true", help="Skip perceptual hash dedup")
    parser.add_argument("--datasets-dir", type=str, default=None,
                        help="Override datasets directory (default: <project>/datasets)")
    args = parser.parse_args()

    # Resolve paths
    project_root = Path(__file__).resolve().parent.parent
    env_path = project_root / ".env"
    load_dotenv(env_path)

    datasets_dir = Path(args.datasets_dir) if args.datasets_dir else project_root / "datasets"
    raw_dir = ensure_dir(datasets_dir / "raw")
    merged_dir = ensure_dir(datasets_dir / "merged")

    print("=" * 60)
    print("Haven PPE Dataset Pipeline")
    print("=" * 60)
    print(f"  Project root:  {project_root}")
    print(f"  Datasets dir:  {datasets_dir}")
    print(f"  Raw downloads: {raw_dir}")
    print(f"  Merged output: {merged_dir}")
    print(f"  Platform:      {platform.system()}")
    print()

    # ── Phase 1: Download ──
    if not args.skip_download:
        print("\n--- PHASE 1: Download Datasets ---\n")

        for ds_name, ds_config in EXTRA_DATASETS.items():
            source = ds_config["source"]
            print(f"\n[{ds_name}] ({source})")
            print(f"  {ds_config['description']}")

            downloader = DOWNLOADERS.get(source)
            if downloader:
                downloader(ds_name, ds_config, raw_dir)
            else:
                print(f"  [SKIP] Unknown source: {source}")

    # ── Update manifest ──
    update_sources_manifest(datasets_dir, raw_dir)

    # ── Phase 2: Merge ──
    if not args.skip_merge:
        print("\n--- PHASE 2: Remap & Merge ---\n")
        stats = merge_datasets(raw_dir, merged_dir, {}, skip_dedup=args.skip_dedup)

        # Save stats
        stats_path = datasets_dir / "merge_stats.json"
        stats_path.write_text(json.dumps(stats, indent=2))
        print(f"\nMerge stats written to {stats_path}")

    print("\nDone!")


if __name__ == "__main__":
    main()
