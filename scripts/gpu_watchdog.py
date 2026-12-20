"""GPU thermal/power watchdog for Haven training runs.

Polls GPU stats every 60s via nvidia-smi (NVIDIA/Vast.ai) or rocm-smi (AMD/homeserver).
If the GPU exceeds safe thermal or power thresholds for a sustained window, sends SIGTERM
to the supplied training PID so ultralytics can save a checkpoint cleanly before exiting.

Usage:
    python scripts/gpu_watchdog.py --pid <training_pid> [--log <path>]
"""

import argparse
import os
import shutil
import signal
import subprocess
import sys
import time
from datetime import datetime

TEMP_LIMIT_C = 95
POWER_LIMIT_W = 280
POLL_INTERVAL_S = 60
TEMP_STRIKES = 3
POWER_STRIKES = 5
ERROR_STRIKES = 3


def _read_nvidia():
    """Return (temp_c, power_w) via nvidia-smi, or (None, None) on error."""
    try:
        r = subprocess.run(
            ["nvidia-smi", "--query-gpu=temperature.gpu,power.draw",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=10,
        )
        if r.returncode != 0:
            return None, None
        temp = power = None
        for line in r.stdout.splitlines():
            line = line.strip()
            if not line:
                continue
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 2:
                try: temp = max(temp or 0, float(parts[0]))
                except ValueError: pass
                try: power = max(power or 0, float(parts[1]))
                except ValueError: pass
        return temp, power
    except Exception:
        return None, None


def _read_rocm():
    """Return (temp_c, power_w) via rocm-smi, or (None, None) on error."""
    try:
        r = subprocess.run(
            ["rocm-smi", "--showtemp", "--showpower", "--csv"],
            capture_output=True, text=True, timeout=10,
        )
        if r.returncode != 0:
            return None, None
        temp = power = None
        for line in r.stdout.splitlines():
            parts = [p.strip() for p in line.split(",")]
            if len(parts) < 2 or not parts[0].startswith("card"):
                continue
            for p in parts[1:]:
                if p.endswith("C") or p.endswith("c"):
                    try: temp = max(temp or 0, float(p.rstrip("Cc")))
                    except ValueError: pass
                elif p.endswith("W") or p.endswith("w"):
                    try: power = max(power or 0, float(p.rstrip("Ww")))
                    except ValueError: pass
                else:
                    try:
                        v = float(p)
                        if v < 150: temp = max(temp or 0, v)
                        else: power = max(power or 0, v)
                    except ValueError:
                        pass
        return temp, power
    except Exception:
        return None, None


def read_gpu():
    """Auto-detect GPU backend and return (temp_c, power_w)."""
    if shutil.which("nvidia-smi"):
        return _read_nvidia()
    if shutil.which("rocm-smi"):
        return _read_rocm()
    return None, None


def pid_alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pid", type=int, required=True)
    ap.add_argument("--log", default=None)
    args = ap.parse_args()

    log_path = args.log or f"logs/gpu_watchdog_{datetime.now():%Y%m%d_%H%M%S}.log"
    os.makedirs(os.path.dirname(log_path) or ".", exist_ok=True)
    logf = open(log_path, "a", buffering=1)

    def log(msg):
        line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
        logf.write(line + "\n")
        print(line, flush=True)

    log(f"watchdog started, monitoring pid={args.pid}")
    log(f"thresholds: temp>{TEMP_LIMIT_C}C x{TEMP_STRIKES}, power>{POWER_LIMIT_W}W x{POWER_STRIKES}")

    temp_strikes = power_strikes = err_strikes = 0

    while True:
        if not pid_alive(args.pid):
            log(f"pid {args.pid} no longer alive, watchdog exiting")
            break

        temp, power = read_gpu()
        if temp is None and power is None:
            err_strikes += 1
            log(f"GPU read failed (strike {err_strikes}/{ERROR_STRIKES})")
            if err_strikes >= ERROR_STRIKES:
                log(f"TRIP: GPU read error x{ERROR_STRIKES} -> SIGTERM {args.pid}")
                try: os.kill(args.pid, signal.SIGTERM)
                except OSError as e: log(f"kill failed: {e}")
                break
        else:
            err_strikes = 0
            log(f"heartbeat temp={temp}C power={power}W")

            if temp is not None and temp > TEMP_LIMIT_C:
                temp_strikes += 1
                log(f"temp over {TEMP_LIMIT_C}C: {temp}C (strike {temp_strikes}/{TEMP_STRIKES})")
                if temp_strikes >= TEMP_STRIKES:
                    log(f"TRIP: thermal -> SIGTERM {args.pid}")
                    try: os.kill(args.pid, signal.SIGTERM)
                    except OSError as e: log(f"kill failed: {e}")
                    break
            else:
                temp_strikes = 0

            if power is not None and power > POWER_LIMIT_W:
                power_strikes += 1
                log(f"power over {POWER_LIMIT_W}W: {power}W (strike {power_strikes}/{POWER_STRIKES})")
                if power_strikes >= POWER_STRIKES:
                    log(f"TRIP: power -> SIGTERM {args.pid}")
                    try: os.kill(args.pid, signal.SIGTERM)
                    except OSError as e: log(f"kill failed: {e}")
                    break
            else:
                power_strikes = 0

        time.sleep(POLL_INTERVAL_S)

    logf.close()
    sys.exit(0)


if __name__ == "__main__":
    main()
