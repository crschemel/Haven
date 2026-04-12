"""
Bulk PPE Dataset Downloader
Downloads training data for safety gear / PPE object detection from
Roboflow Universe, Kaggle, and HuggingFace.

Install:  pip install roboflow kaggle datasets Pillow python-dotenv tqdm
Usage:    python scripts/download_datasets.py [--source roboflow|kaggle|huggingface|all]
"""

import argparse
import os
import shutil
from pathlib import Path

from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Dataset registry
# ---------------------------------------------------------------------------
DATASETS = {
    # === ROBOFLOW UNIVERSE ===
    "hard-hats-20k": {
        "source": "roboflow",
        "workspace": "roboflow-universe-projects",
        "project": "hard-hats-fhbh5",
        "version": 1,
        "format": "yolov8",
        "folder": "roboflow_hard-hats-20k",
        "description": "Hard Hats ~20k images (helmet, head, person)",
    },
    "safety-vests": {
        "source": "roboflow",
        "workspace": "roboflow-universe-projects",
        "project": "safety-vests",
        "version": 1,
        "format": "yolov8",
        "folder": "roboflow_safety-vests",
        "description": "Safety Vests ~3,897 images",
    },
    "ppe-monitoring": {
        "source": "roboflow",
        "workspace": "yolo-1tzix",
        "project": "ppe_monitoring",
        "version": 1,
        "format": "yolov8",
        "folder": "roboflow_ppe-monitoring",
        "description": "PPE Monitoring ~9,900 images, 11 classes (gloves, goggles, hardhats, masks, vests)",
    },
    "ppe-detection": {
        "source": "roboflow",
        "workspace": "ai-project-yolo",
        "project": "ppe-detection-q897z",
        "version": 1,
        "format": "yolov8",
        "folder": "roboflow_ppe-detection",
        "description": "PPE Detection multi-class",
    },
    # === KAGGLE ===
    "sh17-dataset": {
        "source": "kaggle",
        "dataset": "mugheesahmad/sh17-dataset-for-ppe-detection",
        "folder": "kaggle_sh17-ppe",
        "description": "SH17 Dataset 8,099 images, 17 PPE classes",
    },
    "ppe-yolov8": {
        "source": "kaggle",
        "dataset": "shlokraval/ppe-dataset-yolov8",
        "folder": "kaggle_ppe-yolov8",
        "description": "PPE Dataset YOLOv8 format, 2,801 images",
    },
    # === HUGGINGFACE ===
    "protective-equipment": {
        "source": "huggingface",
        "repo": "keremberke/protective-equipment-detection",
        "subset": "full",
        "folder": "hf_protective-equipment",
        "description": "Protective Equipment ~11,978 images",
    },
    "construction-safety": {
        "source": "huggingface",
        "repo": "keremberke/construction-safety-object-detection",
        "subset": "full",
        "folder": "hf_construction-safety",
        "description": "Construction Safety object detection",
    },
}

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def count_images(folder: Path) -> int:
    """Recursively count image files in a folder."""
    if not folder.exists():
        return 0
    return sum(1 for f in folder.rglob("*") if f.suffix.lower() in IMAGE_EXTENSIONS)


def is_already_downloaded(folder: Path) -> bool:
    """True if folder exists and contains at least one image."""
    return folder.exists() and count_images(folder) > 0


def cleanup_empty(folder: Path):
    """Remove folder if it exists but is empty / has no images."""
    if folder.exists() and count_images(folder) == 0:
        shutil.rmtree(folder, ignore_errors=True)


# ---------------------------------------------------------------------------
# API key checks
# ---------------------------------------------------------------------------

def check_api_keys() -> dict:
    """Return dict of {source: bool} indicating which APIs are configured."""
    status = {}

    # Roboflow
    rf_key = os.environ.get("ROBOFLOW_API_KEY", "")
    status["roboflow"] = bool(rf_key and rf_key != "your_key_here")
    if not status["roboflow"]:
        print("[WARN] ROBOFLOW_API_KEY not set — Roboflow downloads will be skipped")

    # Kaggle
    kg_user = os.environ.get("KAGGLE_USERNAME", "")
    kg_key = os.environ.get("KAGGLE_KEY", "")
    kaggle_json = Path.home() / ".kaggle" / "kaggle.json"
    status["kaggle"] = bool((kg_user and kg_key) or kaggle_json.exists())
    if not status["kaggle"]:
        print("[WARN] Kaggle credentials not found — set KAGGLE_USERNAME + KAGGLE_KEY or place kaggle.json in ~/.kaggle/")

    # HuggingFace (works without auth for public datasets)
    status["huggingface"] = True

    return status


# ---------------------------------------------------------------------------
# Downloaders
# ---------------------------------------------------------------------------

def download_roboflow(name: str, config: dict, base_dir: Path) -> int:
    """Download a dataset from Roboflow Universe."""
    target_dir = base_dir / config["folder"]
    target_dir.mkdir(parents=True, exist_ok=True)

    try:
        from roboflow import Roboflow

        rf = Roboflow(api_key=os.environ["ROBOFLOW_API_KEY"])
        project = rf.workspace(config["workspace"]).project(config["project"])
        version = project.version(config["version"])
        version.download(config["format"], location=str(target_dir))

        img_count = count_images(target_dir)
        return img_count

    except Exception as e:
        print(f"  [ERROR] {e}")
        url = f"https://universe.roboflow.com/{config['workspace']}/{config['project']}"
        print(f"  Check the dataset page for correct version number: {url}")
        cleanup_empty(target_dir)
        return 0


def download_kaggle(name: str, config: dict, base_dir: Path) -> int:
    """Download a dataset from Kaggle."""
    target_dir = base_dir / config["folder"]
    target_dir.mkdir(parents=True, exist_ok=True)

    try:
        from kaggle.api.kaggle_api_extended import KaggleApi

        api = KaggleApi()
        api.authenticate()
        api.dataset_download_files(
            config["dataset"],
            path=str(target_dir),
            unzip=True,
        )

        img_count = count_images(target_dir)
        return img_count

    except ImportError:
        print("  [ERROR] kaggle package not installed. Run: pip install kaggle")
        cleanup_empty(target_dir)
        return 0
    except Exception as e:
        print(f"  [ERROR] {e}")
        print("  Ensure KAGGLE_USERNAME and KAGGLE_KEY are set, or ~/.kaggle/kaggle.json exists")
        cleanup_empty(target_dir)
        return 0


def download_huggingface(name: str, config: dict, base_dir: Path) -> int:
    """Download a dataset from HuggingFace and convert annotations to YOLO format."""
    target_dir = base_dir / config["folder"]
    target_dir.mkdir(parents=True, exist_ok=True)

    try:
        from datasets import load_dataset
        from tqdm import tqdm

        print(f"  Loading {config['repo']} from HuggingFace (this may take a while)...")
        ds = load_dataset(config["repo"], name=config.get("subset", "full"))

        # Get class names
        features = ds[list(ds.keys())[0]].features
        class_names = features["objects"].feature["category"].names

        # Save data.yaml
        data_yaml = target_dir / "data.yaml"
        with open(data_yaml, "w") as f:
            f.write(f"nc: {len(class_names)}\n")
            f.write(f"names: {class_names}\n")

        total_images = 0
        for split_name, split_data in ds.items():
            img_dir = target_dir / "images"
            lbl_dir = target_dir / "labels"
            img_dir.mkdir(exist_ok=True)
            lbl_dir.mkdir(exist_ok=True)

            for idx, example in enumerate(tqdm(split_data, desc=f"  {split_name}")):
                image = example["image"]
                img_w, img_h = image.size

                # Save image
                fname = f"{split_name}_{idx:06d}.jpg"
                image.save(str(img_dir / fname), "JPEG")

                # Convert annotations to YOLO format (center_x, center_y, width, height)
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
                with open(lbl_path, "w") as f:
                    f.write("\n".join(label_lines))

                total_images += 1

        return total_images

    except ImportError:
        print("  [ERROR] datasets/Pillow not installed. Run: pip install datasets Pillow")
        cleanup_empty(target_dir)
        return 0
    except Exception as e:
        print(f"  [ERROR] {e}")
        cleanup_empty(target_dir)
        return 0


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

DISPATCHERS = {
    "roboflow": download_roboflow,
    "kaggle": download_kaggle,
    "huggingface": download_huggingface,
}


def main():
    parser = argparse.ArgumentParser(
        description="Bulk download PPE / safety gear training datasets"
    )
    parser.add_argument(
        "--source",
        choices=["roboflow", "kaggle", "huggingface", "all"],
        default="all",
        help="Download from a specific source only (default: all)",
    )
    args = parser.parse_args()

    # Load .env from repo root
    env_path = Path(__file__).parent.parent / ".env"
    load_dotenv(env_path)

    base_dir = Path(__file__).parent.parent / "data" / "raw"
    base_dir.mkdir(parents=True, exist_ok=True)

    api_status = check_api_keys()

    # Filter datasets
    if args.source == "all":
        targets = DATASETS
    else:
        targets = {k: v for k, v in DATASETS.items() if v["source"] == args.source}

    results = {"roboflow": 0, "kaggle": 0, "huggingface": 0}
    skipped = []
    failed = []

    print(f"\nTargeting {len(targets)} datasets from: {args.source}")
    print(f"Download directory: {base_dir}\n")

    for name, config in targets.items():
        target_dir = base_dir / config["folder"]
        source = config["source"]

        # Skip if already downloaded
        if is_already_downloaded(target_dir):
            existing = count_images(target_dir)
            print(f"[SKIP] {name} — already exists ({existing:,} images)")
            skipped.append(name)
            continue

        # Skip if no API credentials
        if not api_status.get(source, False):
            print(f"[SKIP] {name} — no credentials for {source}")
            skipped.append(name)
            continue

        print(f"\n{'=' * 60}")
        print(f"[DOWNLOADING] {name}")
        print(f"  {config['description']}")
        print(f"  Source: {source}  |  Target: {config['folder']}")
        print(f"{'=' * 60}")

        img_count = DISPATCHERS[source](name, config, base_dir)

        if img_count > 0:
            results[source] += img_count
            print(f"[DONE] {name}: {img_count:,} images\n")
        else:
            failed.append(name)
            print(f"[FAILED] {name}\n")

    # Summary
    print("\n" + "=" * 60)
    print("DOWNLOAD SUMMARY")
    print("=" * 60)
    total = sum(results.values())
    for source, count in results.items():
        if count > 0:
            print(f"  {source:15s}: {count:>8,} images")
    print(f"  {'TOTAL':15s}: {total:>8,} images")
    if skipped:
        print(f"\n  Skipped ({len(skipped)}): {', '.join(skipped)}")
    if failed:
        print(f"  Failed  ({len(failed)}): {', '.join(failed)}")

    if total > 0:
        print(f"\nDatasets saved to: {base_dir}")
        print("NOTE: Each dataset retains its original class labels.")
        print("      A separate merge/remap step is needed before training.")


if __name__ == "__main__":
    main()
