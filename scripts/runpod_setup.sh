#!/usr/bin/env bash
# RunPod setup script for Project Haven v5 training.
# Run this once after the pod starts and data is uploaded.
#
# Usage:
#   bash /workspace/Project_Haven/scripts/runpod_setup.sh

set -e
cd /workspace/Project_Haven

echo "=== Haven RunPod Setup ==="

# 1. Install Python deps
echo "--- Installing dependencies ---"
pip install -q ultralytics==8.3.* --upgrade
pip install -q numpy pandas matplotlib tqdm pyyaml pillow

# 2. Verify dataset
echo "--- Verifying dataset sources ---"
FOUND=0
for ds in Haven_trainingdata/Sorted Haven_trainingdata/Unsorted/kaggle_sh17-ppe \
          Haven_trainingdata/Unsorted/kaggle_ppe-yolov8 \
          Haven_trainingdata/Unsorted/roboflow_ppe-monitoring \
          Haven_trainingdata/Unsorted/roboflow_hard-hats-20k \
          Haven_trainingdata/Unsorted/roboflow_safety-vests; do
  if [ -d "$ds" ]; then
    echo "  found: $ds"
    FOUND=$((FOUND+1))
  else
    echo "  missing: $ds (will be skipped)"
  fi
done
echo "  $FOUND source(s) found"

# 3. Run dataset merge
echo "--- Merging datasets into v5_merged ---"
if [ -d "Haven_trainingdata/v5_merged" ]; then
  echo "  v5_merged already exists, skipping merge"
else
  python scripts/merge_datasets_v5.py
fi

# 4. Verify output
TRAIN_COUNT=$(find Haven_trainingdata/v5_merged/train/images -name '*.jpg' -o -name '*.png' 2>/dev/null | wc -l)
echo "  train images: $TRAIN_COUNT"
[ "$TRAIN_COUNT" -gt 1000 ] || { echo "ERROR: too few training images — merge may have failed"; exit 1; }

echo "=== Setup complete — ready to train ==="
echo "Run: bash scripts/run_training_safe.sh --script train_v5.py"
