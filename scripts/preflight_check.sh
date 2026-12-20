#!/usr/bin/env bash
# Preflight checks before launching a Haven training run.
# Exits 0 if all checks pass, non-zero (with loud reason) otherwise.
#
# Usage:
#   bash scripts/preflight_check.sh                # base checks
#   bash scripts/preflight_check.sh --require-ckpt # also require shield/5/weights/last.pt (for resume)

set -u

REQUIRE_CKPT=0
for arg in "$@"; do
  case "$arg" in
    --require-ckpt) REQUIRE_CKPT=1 ;;
  esac
done

PROJECT_ROOT="${HAVEN_PROJECT_ROOT:-/mnt/nvme/ml/Project_Haven}"
cd "$PROJECT_ROOT" || { echo "FAIL: cannot cd to $PROJECT_ROOT"; exit 2; }

fail() { echo "FAIL: $*" >&2; exit 1; }
ok()   { echo "  ok: $*"; }

echo "=== Haven Preflight Checks ==="

# 1. GPU idle (<5% util)
if command -v nvidia-smi >/dev/null 2>&1; then
  UTIL=$(nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader,nounits 2>/dev/null | head -1 | tr -dc '0-9')
  UTIL=${UTIL:-0}
  if [ "$UTIL" -gt 5 ]; then
    fail "GPU is busy (${UTIL}% util). Another job may be running."
  fi
  ok "GPU idle (${UTIL}% util) [nvidia-smi]"
elif command -v rocm-smi >/dev/null 2>&1; then
  UTIL=$(rocm-smi --showuse --csv 2>/dev/null | awk -F, 'NR==2 {gsub(/%/,"",$2); print int($2+0)}')
  UTIL=${UTIL:-0}
  if [ "$UTIL" -gt 5 ]; then
    fail "GPU card 0 is busy (${UTIL}% util). Another job may be running."
  fi
  ok "GPU idle (${UTIL}% util) [rocm-smi]"
else
  echo "  warn: no GPU monitoring tool found, skipping GPU util check"
fi

# 2. No other training processes (match python invocations only, not shells that mention the script)
OTHERS=$(pgrep -af 'python.*(train_v[45]\.py|refine_v5\.py|ultralytics)' | grep -v "preflight_check" | grep -v $$ || true)
if [ -n "$OTHERS" ]; then
  fail "Found existing training processes:\n$OTHERS"
fi
ok "No other training processes"

# 3. Disk headroom (>=100 GB free on project filesystem)
FREE_GB=$(df --output=avail -BG "$PROJECT_ROOT" | tail -1 | tr -dc '0-9')
if [ "${FREE_GB:-0}" -lt 100 ]; then
  fail "Only ${FREE_GB}G free on project disk (need >=100G)"
fi
ok "Disk headroom: ${FREE_GB}G free"

# 4. RAM (>=8 GB free)
FREE_MB=$(free -m | awk '/^Mem:/ {print $7}')
if [ "${FREE_MB:-0}" -lt 8192 ]; then
  fail "Only ${FREE_MB}M RAM available (need >=8192M)"
fi
ok "RAM available: ${FREE_MB}M"

# 5. Dataset intact
DATA_YAML="Haven_trainingdata/v5_merged/data.yaml"
[ -f "$DATA_YAML" ] || fail "Dataset config missing: $DATA_YAML"
ok "Dataset config present: $DATA_YAML"

# 6. Checkpoint present (resume only)
if [ "$REQUIRE_CKPT" -eq 1 ]; then
  CKPT="runs/detect/shield/5/weights/last.pt"
  [ -f "$CKPT" ] || fail "Resume checkpoint missing: $CKPT"
  ok "Resume checkpoint: $CKPT"
fi

# 7. Python interpreter
HAVEN_VENV="${HAVEN_VENV:-/opt/ml/venv/bin/activate}"
if [ "$HAVEN_VENV" = "none" ]; then
  command -v python3 >/dev/null 2>&1 || fail "python3 not found in PATH"
  ok "Python: $(python3 --version 2>&1)"
else
  VENV_PYTHON="$(dirname "$HAVEN_VENV")/python"
  [ -x "$VENV_PYTHON" ] || fail "ML venv not found: $VENV_PYTHON"
  ok "ML venv present: $HAVEN_VENV"
fi

echo "=== All checks passed ==="
exit 0
