"""
Haven PPE Dataset Manager — Unified CLI
=========================================
Single entrypoint for the full data pipeline: download, extract, label, merge, stats.

Usage:
    python scripts/dataset_manager.py download    # Download all premade datasets
    python scripts/dataset_manager.py extract     # Extract frames from video sources
    python scripts/dataset_manager.py label       # Auto-label unlabeled images with Claude
    python scripts/dataset_manager.py merge       # Merge all sources into final dataset
    python scripts/dataset_manager.py stats       # Show dataset statistics
    python scripts/dataset_manager.py status      # Show pipeline status overview

Install:
    pip install -r requirements_data.txt
"""

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

try:
    from tqdm import tqdm
except ImportError:
    def tqdm(iterable, **kwargs):
        return iterable

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
HAVEN_CLASSES = {0: "Hardhat", 1: "Safety Vest", 2: "Gloves", 3: "Goggles", 4: "Boots"}


def count_images(folder: Path) -> int:
    if not folder.exists():
        return 0
    return sum(1 for f in folder.rglob("*") if f.suffix.lower() in IMAGE_EXTENSIONS)


def count_labels(folder: Path) -> int:
    if not folder.exists():
        return 0
    return sum(1 for f in folder.rglob("*.txt")
               if f.name != "classes.txt" and not f.name.startswith("_"))


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

def cmd_download(args, project_root: Path):
    """Download all premade datasets."""
    print("=" * 60)
    print("DOWNLOADING DATASETS")
    print("=" * 60)

    # Run the original download script first
    print("\n--- Original datasets (download_datasets.py) ---")
    import subprocess
    cmd_args = [sys.executable, str(project_root / "scripts" / "download_datasets.py")]
    if args.source:
        cmd_args += ["--source", args.source]
    subprocess.run(cmd_args)

    # Run the new expanded downloader
    print("\n--- Expanded datasets (download_all_datasets.py) ---")
    cmd_args = [sys.executable, str(project_root / "scripts" / "download_all_datasets.py")]
    if args.skip_merge:
        cmd_args.append("--skip-merge")
    subprocess.run(cmd_args)


def cmd_extract(args, project_root: Path):
    """Extract frames from video sources."""
    print("=" * 60)
    print("EXTRACTING VIDEO FRAMES")
    print("=" * 60)

    import subprocess
    cmd_args = [sys.executable, str(project_root / "scripts" / "extract_frames.py")]

    if args.input:
        cmd_args += ["--input", args.input]
    if args.search:
        cmd_args += ["--search", args.search]
    if args.output:
        cmd_args += ["--output", args.output]
    if args.interval:
        cmd_args += ["--interval", str(args.interval)]
    if args.max_videos:
        cmd_args += ["--max-videos", str(args.max_videos)]
    if args.max_frames:
        cmd_args += ["--max-frames", str(args.max_frames)]

    subprocess.run(cmd_args)


def cmd_label(args, project_root: Path):
    """Auto-label images with a vision AI model."""
    print("=" * 60)
    print("AUTO-LABELING")
    print("=" * 60)

    import subprocess
    input_dir = args.input or str(project_root / "datasets" / "frames")
    cmd_args = [sys.executable, str(project_root / "scripts" / "auto_label.py"),
                "--input", input_dir]

    if args.output:
        cmd_args += ["--output", args.output]
    if args.provider:
        cmd_args += ["--provider", args.provider]
    if args.model:
        cmd_args += ["--model", args.model]
    if args.base_url:
        cmd_args += ["--base-url", args.base_url]
    if args.verify:
        cmd_args.append("--verify")
    if args.dry_run:
        cmd_args.append("--dry-run")
    if args.delay:
        cmd_args += ["--delay", str(args.delay)]

    subprocess.run(cmd_args)


def cmd_merge(args, project_root: Path):
    """Merge all sources into final dataset."""
    print("=" * 60)
    print("MERGING DATASETS")
    print("=" * 60)

    import subprocess
    cmd_args = [sys.executable, str(project_root / "scripts" / "download_all_datasets.py"),
                "--skip-download"]

    if args.skip_dedup:
        cmd_args.append("--skip-dedup")

    subprocess.run(cmd_args)


def cmd_stats(args, project_root: Path):
    """Show dataset statistics."""
    datasets_dir = project_root / "datasets"

    print("=" * 60)
    print("HAVEN DATASET STATISTICS")
    print("=" * 60)

    # ── Raw datasets ──
    raw_dir = datasets_dir / "raw"
    if raw_dir.exists():
        print("\n--- Raw Downloaded Datasets ---")
        total_raw = 0
        for sub in sorted(raw_dir.iterdir()):
            if sub.is_dir() and not sub.name.startswith("_"):
                n = count_images(sub)
                if n > 0:
                    print(f"  {sub.name:45s} {n:>8,} images")
                    total_raw += n
        print(f"  {'TOTAL':45s} {total_raw:>8,} images")

    # ── Merged dataset ──
    merged_dir = datasets_dir / "merged"
    if merged_dir.exists():
        print("\n--- Merged Dataset ---")

        for split in ["train", "val", "test"]:
            split_dir = merged_dir / split
            img_count = count_images(split_dir / "images")
            lbl_count = count_labels(split_dir / "labels")

            # Count annotations per class
            class_counts = defaultdict(int)
            total_ann = 0
            lbl_dir = split_dir / "labels"
            if lbl_dir.exists():
                for lbl_file in lbl_dir.glob("*.txt"):
                    for line in lbl_file.read_text().strip().splitlines():
                        parts = line.strip().split()
                        if len(parts) >= 5:
                            cls_id = int(parts[0])
                            class_counts[cls_id] += 1
                            total_ann += 1

            print(f"\n  {split}: {img_count} images, {lbl_count} labels, {total_ann} annotations")
            for cls_id in sorted(class_counts.keys()):
                name = HAVEN_CLASSES.get(cls_id, f"unknown_{cls_id}")
                print(f"    [{cls_id}] {name:15s}: {class_counts[cls_id]:>8,}")

    # ── Frames (unlabeled) ──
    frames_dir = datasets_dir / "frames"
    if frames_dir.exists():
        n_frames = count_images(frames_dir)
        n_labels = count_labels(frames_dir)
        print(f"\n--- Extracted Frames ---")
        print(f"  Total frames:  {n_frames}")
        print(f"  Labeled:       {n_labels}")
        print(f"  Unlabeled:     {n_frames - n_labels}")

    # ── Sources manifest ──
    manifest_path = datasets_dir / "sources.json"
    if manifest_path.exists():
        print("\n--- Dataset Sources ---")
        manifest = json.loads(manifest_path.read_text())
        for name, info in manifest.items():
            status = "OK" if info.get("downloaded") else "NOT DOWNLOADED"
            imgs = info.get("image_count", 0)
            classes = ", ".join(info.get("haven_classes_mapped", []))
            print(f"  [{status:14s}] {name:35s} {imgs:>6} imgs  ({classes})")
            print(f"    {info.get('url', '')}")

    # ── Merge stats ──
    stats_path = datasets_dir / "merge_stats.json"
    if stats_path.exists():
        print("\n--- Last Merge Stats ---")
        stats = json.loads(stats_path.read_text())
        print(f"  Total images:      {stats.get('total_images', 0):,}")
        print(f"  Total annotations: {stats.get('total_annotations', 0):,}")
        for cls_id_str, count in stats.get("class_counts", {}).items():
            cls_id = int(cls_id_str)
            print(f"    [{cls_id}] {HAVEN_CLASSES.get(cls_id, '?'):15s}: {count:>8,}")
        for split, count in stats.get("splits", {}).items():
            print(f"  {split}: {count:,}")

    # ── Original data/ directory ──
    data_dir = project_root / "data"
    if data_dir.exists():
        print(f"\n--- Original data/ Directory ---")
        for split in ["train", "val", "test"]:
            split_dir = data_dir / split
            if split_dir.exists():
                imgs = count_images(split_dir / "images")
                lbls = count_labels(split_dir / "labels")
                print(f"  {split}: {imgs} images, {lbls} labels")


def cmd_status(args, project_root: Path):
    """Show pipeline status overview."""
    datasets_dir = project_root / "datasets"

    print("=" * 60)
    print("HAVEN DATA PIPELINE STATUS")
    print("=" * 60)

    checks = []

    # Check raw downloads
    raw_dir = datasets_dir / "raw"
    raw_count = count_images(raw_dir) if raw_dir.exists() else 0
    checks.append(("Raw datasets downloaded", raw_count > 0, f"{raw_count:,} images"))

    # Check merged dataset
    merged_dir = datasets_dir / "merged"
    merged_count = count_images(merged_dir) if merged_dir.exists() else 0
    checks.append(("Merged dataset built", merged_count > 0, f"{merged_count:,} images"))

    # Check frames
    frames_dir = datasets_dir / "frames"
    frames_count = count_images(frames_dir) if frames_dir.exists() else 0
    checks.append(("Video frames extracted", frames_count > 0, f"{frames_count:,} frames"))

    # Check labels on frames
    frames_labeled = count_labels(frames_dir) if frames_dir.exists() else 0
    checks.append(("Frames auto-labeled", frames_labeled > 0, f"{frames_labeled:,} labeled"))

    # Check sources manifest
    manifest_path = datasets_dir / "sources.json"
    checks.append(("Sources manifest exists", manifest_path.exists(), str(manifest_path)))

    # Check API keys
    import os
    from dotenv import load_dotenv
    load_dotenv(project_root / ".env")

    rf_key = bool(os.environ.get("ROBOFLOW_API_KEY", ""))
    checks.append(("ROBOFLOW_API_KEY set", rf_key, ""))

    kg_key = bool(os.environ.get("KAGGLE_USERNAME", "")) or (Path.home() / ".kaggle" / "kaggle.json").exists()
    checks.append(("Kaggle credentials", kg_key, ""))

    claude_key = bool(os.environ.get("ANTHROPIC_API_KEY", ""))
    checks.append(("ANTHROPIC_API_KEY set", claude_key, ""))

    for label, ok, detail in checks:
        icon = "[OK]  " if ok else "[  ]  "
        line = f"  {icon}{label:35s}"
        if detail:
            line += f"  {detail}"
        print(line)

    print("\nPipeline steps:")
    print("  1. python dataset_manager.py download    # Download premade datasets")
    print("  2. python dataset_manager.py extract      # Extract frames from videos")
    print("  3. python dataset_manager.py label        # Auto-label with Claude")
    print("  4. python dataset_manager.py merge        # Merge into unified dataset")
    print("  5. python dataset_manager.py stats        # View statistics")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    project_root = Path(__file__).resolve().parent.parent

    parser = argparse.ArgumentParser(
        description="Haven PPE Dataset Manager",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Commands:
  download    Download all premade PPE datasets
  extract     Extract frames from video files or YouTube
  label       Auto-label images using Claude vision
  merge       Merge all datasets into unified train/val/test
  stats       Show dataset statistics
  status      Show pipeline status overview
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Pipeline command")

    # ── download ──
    p_dl = subparsers.add_parser("download", help="Download premade datasets")
    p_dl.add_argument("--source", choices=["roboflow", "kaggle", "huggingface", "all"], default="all")
    p_dl.add_argument("--skip-merge", action="store_true")

    # ── extract ──
    p_ex = subparsers.add_parser("extract", help="Extract frames from videos")
    p_ex.add_argument("--input", type=str, help="Video file or YouTube URL")
    p_ex.add_argument("--search", type=str, help="Search YouTube for this query")
    p_ex.add_argument("--output", type=str, help="Output directory")
    p_ex.add_argument("--interval", type=float, default=2.0)
    p_ex.add_argument("--max-videos", type=int, default=5)
    p_ex.add_argument("--max-frames", type=int, default=0)

    # ── label ──
    p_lb = subparsers.add_parser("label", help="Auto-label with a vision AI model")
    p_lb.add_argument("--input", type=str, help="Directory of images")
    p_lb.add_argument("--output", type=str, help="Output directory for labels")
    p_lb.add_argument("--provider", type=str, default=None,
                      help="anthropic (default), openai, gemini, openrouter, ollama or custom")
    p_lb.add_argument("--model", type=str, default=None)
    p_lb.add_argument("--base-url", type=str, default=None)
    p_lb.add_argument("--verify", action="store_true")
    p_lb.add_argument("--dry-run", action="store_true")
    p_lb.add_argument("--delay", type=float, default=0.5)

    # ── merge ──
    p_mg = subparsers.add_parser("merge", help="Merge datasets into unified split")
    p_mg.add_argument("--skip-dedup", action="store_true")

    # ── stats ──
    subparsers.add_parser("stats", help="Show dataset statistics")

    # ── status ──
    subparsers.add_parser("status", help="Show pipeline status")

    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        sys.exit(0)

    commands = {
        "download": cmd_download,
        "extract": cmd_extract,
        "label": cmd_label,
        "merge": cmd_merge,
        "stats": cmd_stats,
        "status": cmd_status,
    }

    cmd_func = commands.get(args.command)
    if cmd_func:
        cmd_func(args, project_root)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
