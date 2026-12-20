#!/usr/bin/env bash
# Vast.ai setup script for Project Haven v5 training.
# Run once after the instance starts and the project is uploaded.
#
# ── BEFORE running this script ─────────────────────────────────────────────────
#
# Instance details:
#   IP:   <INSTANCE_IP>
#   Port: <SSH_PORT>
#   SSH:  ssh -p <SSH_PORT> root@<INSTANCE_IP> -L 8080:localhost:8080
#         (the -L flag tunnels port 8080 — opens any web UI at http://localhost:8080)
#
# Run all commands below from Git Bash on Windows.
#
# 1. Upload scripts + config (fast, no dataset):
#    rsync -avz --progress -e "ssh -p <SSH_PORT>" \
#      --exclude Haven_trainingdata --exclude runs --exclude __pycache__ \
#      /c/Users/caleb/Desktop/Project_Haven/ \
#      root@<INSTANCE_IP>:/workspace/Project_Haven/
#
# 2. Upload the dataset (pick one):
#
#    Option A — upload v5_merged directly (fastest, skip merge on instance):
#      rsync -avz --progress -e "ssh -p <SSH_PORT>" \
#        /c/Users/caleb/Desktop/Project_Haven/Haven_trainingdata/v5_merged/ \
#        root@<INSTANCE_IP>:/workspace/Project_Haven/Haven_trainingdata/v5_merged/
#
#    Option B — upload source datasets and merge on instance:
#      rsync -avz --progress -e "ssh -p <SSH_PORT>" \
#        /c/Users/caleb/Desktop/Project_Haven/Haven_trainingdata/ \
#        root@<INSTANCE_IP>:/workspace/Project_Haven/Haven_trainingdata/
#
# 3. SSH in and run this script:
#    ssh -p <SSH_PORT> root@<INSTANCE_IP> -L 8080:localhost:8080
#    bash /workspace/Project_Haven/scripts/vastai_setup.sh
#
# ───────────────────────────────────────────────────────────────────────────────

set -e

PROJECT_ROOT="/workspace/Project_Haven"

echo "=== Haven Vast.ai Setup ==="
echo "  Project root : $PROJECT_ROOT"

cd "$PROJECT_ROOT" || {
  echo "ERROR: $PROJECT_ROOT not found."
  echo "Upload the project first — see the script header for rsync commands."
  exit 1
}

# 1. Install Python deps (system Python on Vast.ai PyTorch images — no venv needed)
echo ""
echo "--- Installing dependencies ---"
pip install -q "ultralytics==8.3.*" --upgrade
pip install -q numpy pandas matplotlib tqdm pyyaml pillow python-dotenv roboflow
echo "  done"

# 2. Persist env vars so run_training_safe.sh works without manual export
echo ""
echo "--- Setting environment variables ---"
grep -qxF "export HAVEN_PROJECT_ROOT=$PROJECT_ROOT" ~/.bashrc 2>/dev/null || \
  echo "export HAVEN_PROJECT_ROOT=$PROJECT_ROOT" >> ~/.bashrc
grep -qxF "export HAVEN_VENV=none" ~/.bashrc 2>/dev/null || \
  echo "export HAVEN_VENV=none" >> ~/.bashrc
export HAVEN_PROJECT_ROOT="$PROJECT_ROOT"
export HAVEN_VENV="none"
echo "  HAVEN_PROJECT_ROOT=$HAVEN_PROJECT_ROOT"
echo "  HAVEN_VENV=$HAVEN_VENV"

# 3. Verify dataset sources
echo ""
echo "--- Verifying dataset sources ---"
FOUND=0
for ds in Haven_trainingdata/Sorted \
          Haven_trainingdata/Unsorted/kaggle_sh17-ppe \
          Haven_trainingdata/Unsorted/kaggle_ppe-yolov8 \
          Haven_trainingdata/Unsorted/roboflow_ppe-monitoring \
          Haven_trainingdata/Unsorted/roboflow_hard-hats-20k \
          Haven_trainingdata/Unsorted/roboflow_safety-vests; do
  if [ -d "$ds" ]; then
    echo "  found   : $ds"
    FOUND=$((FOUND + 1))
  else
    echo "  missing : $ds (will be skipped by merge)"
  fi
done
echo "  $FOUND source dataset(s) found"

# 4. Run dataset merge if v5_merged doesn't exist yet
echo ""
echo "--- Dataset merge ---"
if [ -d "Haven_trainingdata/v5_merged/train/images" ]; then
  TRAIN_COUNT=$(find Haven_trainingdata/v5_merged/train/images \
    -name '*.jpg' -o -name '*.png' 2>/dev/null | wc -l)
  echo "  v5_merged already exists ($TRAIN_COUNT train images), skipping merge"
else
  echo "  Running merge_datasets_v5.py..."
  python scripts/merge_datasets_v5.py
fi

# 5. Verify output
TRAIN_COUNT=$(find Haven_trainingdata/v5_merged/train/images \
  -name '*.jpg' -o -name '*.png' 2>/dev/null | wc -l)
echo "  train images: $TRAIN_COUNT"
[ "$TRAIN_COUNT" -gt 1000 ] || {
  echo "ERROR: too few training images ($TRAIN_COUNT) — merge may have failed"
  exit 1
}

# 6. GPU info
echo ""
echo "--- GPU ---"
nvidia-smi --query-gpu=name,memory.total,driver_version \
  --format=csv,noheader 2>/dev/null || echo "  warn: nvidia-smi not available"

# 7. Start tmux if not already running (recommended for long training runs)
echo ""
echo "=== Setup complete ==="
echo ""
echo "Start training inside a tmux session so it survives SSH disconnects:"
echo ""
echo "  tmux new -s train"
echo "  cd $PROJECT_ROOT"
echo "  HAVEN_PROJECT_ROOT=$PROJECT_ROOT HAVEN_VENV=none \\"
echo "    bash scripts/run_training_safe.sh --script train_v5.py"
echo ""
echo "Detach from tmux: Ctrl+B then D"
echo "Reattach later:   tmux attach -t train"
echo ""
echo "Download weights after training (run from Git Bash on Windows):"
echo "  rsync -avz --progress -e 'ssh -p <SSH_PORT>' \\"
echo "    root@<INSTANCE_IP>:/workspace/Project_Haven/runs/detect/shield/ \\"
echo "    /c/Users/caleb/Desktop/Project_Haven/runs/detect/shield/"
