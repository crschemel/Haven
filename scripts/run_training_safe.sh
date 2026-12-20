#!/usr/bin/env bash
# Safe training launcher for Haven.
# - Runs preflight checks
# - Starts GPU watchdog in the background
# - Tees logs to logs/<script>_<timestamp>.log
# - Traps SIGINT/SIGTERM and forwards to training so ultralytics saves a checkpoint
# - Auto-restarts training up to MAX_RETRIES on unclean exit (adds --resume)
#
# Usage:
#   bash scripts/run_training_safe.sh --script train_v5.py [--resume] [extra args...]
#   bash scripts/run_training_safe.sh --script refine_v5.py [extra args...]
#
# Defaults to train_v5.py if --script not given. --resume is supported for both phases.

set -u

PROJECT_ROOT="${HAVEN_PROJECT_ROOT:-/mnt/nvme/ml/Project_Haven}"
cd "$PROJECT_ROOT" || { echo "cannot cd to $PROJECT_ROOT"; exit 2; }

SCRIPT="train_v5.py"
PASS_ARGS=()
REQUIRE_CKPT=""
RESUME_FLAG=0

while [ $# -gt 0 ]; do
  case "$1" in
    --script) SCRIPT="$2"; shift 2 ;;
    --resume) RESUME_FLAG=1; PASS_ARGS+=("--resume"); REQUIRE_CKPT="--require-ckpt"; shift ;;
    *) PASS_ARGS+=("$1"); shift ;;
  esac
done

mkdir -p logs

TS=$(date +%Y%m%d_%H%M%S)
BASENAME=${SCRIPT%.py}
TRAIN_LOG="logs/${BASENAME}_${TS}.log"
WD_LOG="logs/gpu_watchdog_${TS}.log"

echo "=== run_training_safe ==="
echo "  script     : $SCRIPT"
echo "  extra args : ${PASS_ARGS[*]:-(none)}"
echo "  train log  : $TRAIN_LOG"
echo "  watchdog   : $WD_LOG"

bash scripts/preflight_check.sh $REQUIRE_CKPT || { echo "preflight failed, aborting"; exit 1; }

MAX_RETRIES=3
attempt=0
RC=0

# Activate venv (skip if HAVEN_VENV=none, e.g. on Vast.ai with system Python)
_VENV="${HAVEN_VENV:-/opt/ml/venv/bin/activate}"
if [ "$_VENV" != "none" ] && [ -f "$_VENV" ]; then
  # shellcheck disable=SC1091
  source "$_VENV"
fi

cleanup() {
  if [ -n "${WD_PID:-}" ] && kill -0 "$WD_PID" 2>/dev/null; then
    kill "$WD_PID" 2>/dev/null || true
  fi
  if [ -n "${TRAIN_PID:-}" ] && kill -0 "$TRAIN_PID" 2>/dev/null; then
    echo "forwarding SIGTERM to training pid $TRAIN_PID"
    kill -TERM "$TRAIN_PID" 2>/dev/null || true
    wait "$TRAIN_PID" 2>/dev/null || true
  fi
}
trap cleanup INT TERM

while [ "$attempt" -lt "$MAX_RETRIES" ]; do
  attempt=$((attempt + 1))
  echo "--- attempt $attempt/$MAX_RETRIES at $(date) ---" | tee -a "$TRAIN_LOG"

  # Launch training in background so we can capture PID and start watchdog
  ( python -u "scripts/$SCRIPT" "${PASS_ARGS[@]}" 2>&1 ) >> "$TRAIN_LOG" 2>&1 &
  TRAIN_PID=$!
  echo "training pid: $TRAIN_PID" | tee -a "$TRAIN_LOG"

  # Start watchdog
  python -u scripts/gpu_watchdog.py --pid "$TRAIN_PID" --log "$WD_LOG" &
  WD_PID=$!

  # Wait on training
  wait "$TRAIN_PID"
  RC=$?
  echo "training exited with rc=$RC at $(date)" | tee -a "$TRAIN_LOG"

  # Stop watchdog
  if kill -0 "$WD_PID" 2>/dev/null; then
    kill "$WD_PID" 2>/dev/null || true
    wait "$WD_PID" 2>/dev/null || true
  fi

  if [ "$RC" -eq 0 ]; then
    echo "training succeeded" | tee -a "$TRAIN_LOG"
    break
  fi

  if [ "$attempt" -lt "$MAX_RETRIES" ]; then
    echo "retrying in 30s (adding --resume if not already set)..." | tee -a "$TRAIN_LOG"
    if [ "$RESUME_FLAG" -eq 0 ]; then
      PASS_ARGS+=("--resume")
      RESUME_FLAG=1
    fi
    sleep 30
  else
    echo "max retries exhausted" | tee -a "$TRAIN_LOG"
  fi
done

exit "$RC"
