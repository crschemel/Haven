"""
Construction Site Video Frame Extractor
========================================
Extracts frames from video files or YouTube URLs for PPE training data.
Applies filtering to skip dark, blurry, or near-duplicate frames.

Usage:
    # From a local video file
    python scripts/extract_frames.py --input video.mp4 --output datasets/frames/

    # From a YouTube URL
    python scripts/extract_frames.py --input "https://youtube.com/watch?v=..." --output datasets/frames/

    # Custom interval (1 frame every 5 seconds)
    python scripts/extract_frames.py --input video.mp4 --output datasets/frames/ --interval 5

    # Search and download construction site videos
    python scripts/extract_frames.py --search "construction site CCTV" --max-videos 5 --output datasets/frames/

Install:
    pip install -r requirements_data.txt
"""

import argparse
import hashlib
import os
import platform
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

try:
    import cv2
    HAS_CV2 = True
except ImportError:
    HAS_CV2 = False

try:
    from PIL import Image
    import imagehash
    HAS_IMAGEHASH = True
except ImportError:
    HAS_IMAGEHASH = False

try:
    from tqdm import tqdm
except ImportError:
    def tqdm(iterable, **kwargs):
        return iterable


# ---------------------------------------------------------------------------
# YouTube search queries for construction site footage
# ---------------------------------------------------------------------------
SEARCH_QUERIES = [
    "construction site CCTV footage",
    "construction site safety camera",
    "construction site timelapse workers",
    "building construction workers safety",
    "construction site surveillance camera",
    "construction workers PPE safety",
    "factory floor safety camera footage",
    "warehouse safety CCTV",
]


# ---------------------------------------------------------------------------
# Video download (YouTube / URL)
# ---------------------------------------------------------------------------

def is_url(s: str) -> bool:
    return s.startswith("http://") or s.startswith("https://") or s.startswith("www.")


def download_video(url: str, output_dir: Path) -> Path:
    """Download a video using yt-dlp. Returns path to downloaded file."""
    output_dir.mkdir(parents=True, exist_ok=True)

    # Use yt-dlp to download
    output_template = str(output_dir / "%(title).50s_%(id)s.%(ext)s")

    cmd = [
        sys.executable, "-m", "yt_dlp",
        "--format", "best[height<=720][ext=mp4]/best[height<=720]/best",
        "--output", output_template,
        "--no-playlist",
        "--max-filesize", "500M",
        "--print", "after_move:filepath",
        url,
    ]

    print(f"  Downloading: {url}")
    result = subprocess.run(cmd, capture_output=True, text=True)

    if result.returncode != 0:
        print(f"  [ERROR] yt-dlp failed: {result.stderr[:200]}")
        return None

    # Get the downloaded file path from stdout
    filepath = result.stdout.strip().splitlines()[-1] if result.stdout.strip() else None
    if filepath and Path(filepath).exists():
        print(f"  [OK] Downloaded: {Path(filepath).name}")
        return Path(filepath)

    # Fallback: find the most recent file in output_dir
    files = sorted(output_dir.glob("*.*"), key=lambda f: f.stat().st_mtime, reverse=True)
    video_exts = {".mp4", ".mkv", ".webm", ".avi", ".mov"}
    for f in files:
        if f.suffix.lower() in video_exts:
            return f

    print("  [ERROR] Could not find downloaded video file")
    return None


def search_and_download_videos(queries: list, output_dir: Path, max_videos: int = 5) -> list:
    """Search YouTube for construction site videos and download them."""
    output_dir.mkdir(parents=True, exist_ok=True)
    downloaded = []

    for query in queries:
        if len(downloaded) >= max_videos:
            break

        print(f"\n  Searching YouTube: \"{query}\"")
        cmd = [
            sys.executable, "-m", "yt_dlp",
            f"ytsearch{min(3, max_videos - len(downloaded))}:{query}",
            "--print", "url",
            "--no-download",
            "--flat-playlist",
        ]

        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            print(f"  [WARN] Search failed: {result.stderr[:100]}")
            continue

        urls = [line.strip() for line in result.stdout.strip().splitlines() if line.strip()]

        for url in urls:
            if len(downloaded) >= max_videos:
                break
            video_path = download_video(url, output_dir)
            if video_path:
                downloaded.append(video_path)

    return downloaded


# ---------------------------------------------------------------------------
# Frame extraction with filtering
# ---------------------------------------------------------------------------

def compute_brightness(frame: np.ndarray) -> float:
    """Compute average brightness of a frame (0-255)."""
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    return float(np.mean(gray))


def compute_blur_score(frame: np.ndarray) -> float:
    """Compute Laplacian variance as a blur metric (higher = sharper)."""
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def frames_are_similar(frame1: np.ndarray, frame2: np.ndarray, threshold: float = 0.95) -> bool:
    """Check if two frames are near-duplicates using histogram correlation."""
    if frame1 is None or frame2 is None:
        return False

    # Resize for faster comparison
    size = (64, 64)
    f1 = cv2.resize(frame1, size)
    f2 = cv2.resize(frame2, size)

    # Compare histograms
    hist1 = cv2.calcHist([f1], [0, 1, 2], None, [8, 8, 8], [0, 256, 0, 256, 0, 256])
    hist2 = cv2.calcHist([f2], [0, 1, 2], None, [8, 8, 8], [0, 256, 0, 256, 0, 256])

    cv2.normalize(hist1, hist1)
    cv2.normalize(hist2, hist2)

    score = cv2.compareHist(hist1, hist2, cv2.HISTCMP_CORREL)
    return score > threshold


def extract_frames(
    video_path: Path,
    output_dir: Path,
    interval: float = 2.0,
    min_brightness: float = 30.0,
    max_brightness: float = 245.0,
    min_blur_score: float = 20.0,
    similarity_threshold: float = 0.95,
    max_frames: int = 0,
    resize_max: int = 1280,
) -> dict:
    """
    Extract frames from a video file with quality filtering.

    Args:
        video_path: Path to video file
        output_dir: Directory to save extracted frames
        interval: Seconds between frame captures
        min_brightness: Skip frames darker than this
        max_brightness: Skip frames brighter than this (overexposed)
        min_blur_score: Skip frames blurrier than this
        similarity_threshold: Skip frames too similar to previous
        max_frames: Max frames to extract (0 = unlimited)
        resize_max: Resize frames so longest edge <= this

    Returns:
        Stats dict with counts of saved, skipped, etc.
    """
    if not HAS_CV2:
        print("[ERROR] opencv-python not installed. Run: pip install opencv-python")
        return {"error": "opencv not installed"}

    output_dir.mkdir(parents=True, exist_ok=True)

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        print(f"[ERROR] Cannot open video: {video_path}")
        return {"error": f"Cannot open {video_path}"}

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    duration = total_frames / fps if fps > 0 else 0
    frame_interval = int(fps * interval)

    video_stem = video_path.stem[:40]

    print(f"\n  Video: {video_path.name}")
    print(f"  FPS: {fps:.1f}, Duration: {duration:.0f}s, Total frames: {total_frames}")
    print(f"  Extracting 1 frame every {interval}s (every {frame_interval} frames)")

    stats = {
        "total_checked": 0,
        "saved": 0,
        "skipped_dark": 0,
        "skipped_bright": 0,
        "skipped_blur": 0,
        "skipped_duplicate": 0,
    }

    prev_frame = None
    frame_idx = 0
    pbar = tqdm(total=int(duration / interval) if duration > 0 else None, desc="  Extracting")

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        if frame_idx % frame_interval != 0:
            frame_idx += 1
            continue

        stats["total_checked"] += 1
        pbar.update(1)

        if max_frames > 0 and stats["saved"] >= max_frames:
            break

        # ── Filter: brightness ──
        brightness = compute_brightness(frame)
        if brightness < min_brightness:
            stats["skipped_dark"] += 1
            frame_idx += 1
            continue
        if brightness > max_brightness:
            stats["skipped_bright"] += 1
            frame_idx += 1
            continue

        # ── Filter: blur ──
        blur = compute_blur_score(frame)
        if blur < min_blur_score:
            stats["skipped_blur"] += 1
            frame_idx += 1
            continue

        # ── Filter: similarity to previous ──
        if frames_are_similar(frame, prev_frame, similarity_threshold):
            stats["skipped_duplicate"] += 1
            frame_idx += 1
            continue

        # ── Resize ──
        h, w = frame.shape[:2]
        if max(h, w) > resize_max:
            scale = resize_max / max(h, w)
            frame = cv2.resize(frame, (int(w * scale), int(h * scale)))

        # ── Save ──
        timestamp = frame_idx / fps
        filename = f"{video_stem}_f{frame_idx:08d}_t{timestamp:.1f}s.jpg"
        out_path = output_dir / filename
        cv2.imwrite(str(out_path), frame, [cv2.IMWRITE_JPEG_QUALITY, 92])

        stats["saved"] += 1
        prev_frame = frame.copy()
        frame_idx += 1

    pbar.close()
    cap.release()

    print(f"\n  Results: {stats['saved']} frames saved")
    print(f"    Checked: {stats['total_checked']}")
    print(f"    Skipped (dark):      {stats['skipped_dark']}")
    print(f"    Skipped (bright):    {stats['skipped_bright']}")
    print(f"    Skipped (blurry):    {stats['skipped_blur']}")
    print(f"    Skipped (duplicate): {stats['skipped_duplicate']}")

    return stats


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Extract frames from construction site videos for PPE training data"
    )
    parser.add_argument("--input", type=str, help="Video file path or YouTube URL")
    parser.add_argument("--output", type=str, default=None,
                        help="Output directory for frames (default: datasets/frames/)")
    parser.add_argument("--interval", type=float, default=2.0,
                        help="Seconds between frame captures (default: 2.0)")
    parser.add_argument("--search", type=str, default=None,
                        help="Search YouTube for this query and download videos")
    parser.add_argument("--max-videos", type=int, default=5,
                        help="Max videos to download when searching (default: 5)")
    parser.add_argument("--max-frames", type=int, default=0,
                        help="Max frames per video (0=unlimited)")
    parser.add_argument("--min-brightness", type=float, default=30.0)
    parser.add_argument("--max-brightness", type=float, default=245.0)
    parser.add_argument("--min-blur", type=float, default=20.0)
    parser.add_argument("--similarity", type=float, default=0.95,
                        help="Similarity threshold for dedup (0-1, higher = stricter)")
    parser.add_argument("--resize", type=int, default=1280,
                        help="Resize frames so longest edge <= this (default: 1280)")
    args = parser.parse_args()

    project_root = Path(__file__).resolve().parent.parent
    output_dir = Path(args.output) if args.output else project_root / "datasets" / "frames"
    output_dir.mkdir(parents=True, exist_ok=True)

    video_dl_dir = project_root / "datasets" / "videos"
    video_dl_dir.mkdir(parents=True, exist_ok=True)

    all_stats = []

    # ── Mode 1: Search YouTube ──
    if args.search:
        print("=" * 60)
        print(f"Searching YouTube for: \"{args.search}\"")
        print("=" * 60)

        video_paths = search_and_download_videos(
            [args.search], video_dl_dir, max_videos=args.max_videos
        )

        for vp in video_paths:
            stats = extract_frames(
                vp, output_dir,
                interval=args.interval,
                min_brightness=args.min_brightness,
                max_brightness=args.max_brightness,
                min_blur_score=args.min_blur,
                similarity_threshold=args.similarity,
                max_frames=args.max_frames,
                resize_max=args.resize,
            )
            all_stats.append(stats)

    # ── Mode 2: Process input (file or URL) ──
    elif args.input:
        input_path = args.input

        if is_url(input_path):
            print("=" * 60)
            print(f"Downloading video from: {input_path}")
            print("=" * 60)
            video_path = download_video(input_path, video_dl_dir)
            if video_path is None:
                print("[ERROR] Download failed")
                sys.exit(1)
        else:
            video_path = Path(input_path)
            if not video_path.exists():
                print(f"[ERROR] File not found: {video_path}")
                sys.exit(1)

        stats = extract_frames(
            video_path, output_dir,
            interval=args.interval,
            min_brightness=args.min_brightness,
            max_brightness=args.max_brightness,
            min_blur_score=args.min_blur,
            similarity_threshold=args.similarity,
            max_frames=args.max_frames,
            resize_max=args.resize,
        )
        all_stats.append(stats)

    # ── Mode 3: Default search queries ──
    else:
        print("=" * 60)
        print("Searching for construction site footage...")
        print("=" * 60)
        print("\nUsing default search queries:")
        for q in SEARCH_QUERIES:
            print(f"  - {q}")

        video_paths = search_and_download_videos(
            SEARCH_QUERIES, video_dl_dir, max_videos=args.max_videos
        )

        for vp in video_paths:
            stats = extract_frames(
                vp, output_dir,
                interval=args.interval,
                min_brightness=args.min_brightness,
                max_brightness=args.max_brightness,
                min_blur_score=args.min_blur,
                similarity_threshold=args.similarity,
                max_frames=args.max_frames,
                resize_max=args.resize,
            )
            all_stats.append(stats)

    # ── Summary ──
    if all_stats:
        total_saved = sum(s.get("saved", 0) for s in all_stats)
        print("\n" + "=" * 60)
        print(f"TOTAL: {total_saved} frames extracted from {len(all_stats)} video(s)")
        print(f"Output: {output_dir}")
        print("=" * 60)
        print("\nThese frames need labeling before training.")
        print("Run: python scripts/auto_label.py --input", str(output_dir))
    else:
        print("\nNo videos processed. Use --input <file/url> or --search <query>")


if __name__ == "__main__":
    main()
