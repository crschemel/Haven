"""
Haven Pi API -- FastAPI server that runs as a daemon thread inside haven-monitor.

Endpoints:
  GET  /health                  -- ping / discovery
  GET  /stream                  -- MJPEG live camera feed
  GET  /violations              -- JSONL log with ?limit and ?since filtering
  GET  /violations/summary      -- per-class violation counts for the current day
  GET  /stats                   -- CPU, RAM, temp, FPS, service status
  GET  /model-info              -- model version, class names, input size, training metrics
  POST /service/{action}        -- start | stop | restart haven-monitor
"""

import json
import logging
import os
import subprocess
from collections import Counter
from datetime import datetime, date
from pathlib import Path

import psutil
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

log = logging.getLogger(__name__)

# Populated by main.py before the API thread starts
shared_state = None
config = {}


def create_app(state, cfg: dict) -> FastAPI:
    global shared_state, config
    shared_state = state
    config = cfg

    app = FastAPI(title="Haven Pi API", docs_url=None, redoc_url=None)

    # Allow Electron renderer to hit MJPEG stream directly
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ------------------------------------------------------------------ health

    @app.get("/health")
    def health():
        return {
            "status": "ok",
            "pi_name": config.get("api", {}).get("pi_name", "Haven-Pi"),
        }

    # ------------------------------------------------------------------ stream

    @app.get("/stream")
    def stream():
        def generate():
            while True:
                # Wait up to 2s for a new frame; if none, send last known frame
                # so the client doesn't stall indefinitely
                shared_state.frame_event.wait(timeout=2.0)
                shared_state.frame_event.clear()
                frame = shared_state.get_frame()
                if not frame:
                    continue
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n\r\n"
                    + frame
                    + b"\r\n"
                )

        return StreamingResponse(
            generate(),
            media_type="multipart/x-mixed-replace; boundary=frame",
        )

    # --------------------------------------------------------------- violations

    @app.get("/violations")
    def violations(limit: int = 100, since: str = None):
        log_file = Path(
            config.get("logging", {}).get(
                "log_file", "/var/log/haven-monitor/violations.jsonl"
            )
        )
        if not log_file.exists():
            return {"violations": [], "count": 0}

        since_dt = None
        if since:
            try:
                since_dt = datetime.fromisoformat(since)
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid 'since' timestamp")

        records = _tail_jsonl(log_file, limit, since_dt)
        return {"violations": records, "count": len(records)}

    # -------------------------------------------------------- violations/summary

    @app.get("/violations/summary")
    def violations_summary():
        """Per-class violation counts for the current day.

        Scans today's violation log entries and counts how many times each
        PPE class was flagged as missing. Useful for dashboard statistics.
        """
        log_file = Path(
            config.get("logging", {}).get(
                "log_file", "/var/log/haven-monitor/violations.jsonl"
            )
        )

        class_names = ["Hardhat", "Safety Vest", "Gloves", "Goggles", "Boots"]
        today = date.today().isoformat()

        class_counts = Counter()
        total_violations = 0

        if log_file.exists():
            # Read all entries from today (scan from end for efficiency)
            today_records = _tail_jsonl(log_file, limit=10000, since_dt=datetime.fromisoformat(today + "T00:00:00"))
            for record in today_records:
                total_violations += 1
                missing = record.get("missing_classes", [])
                for cls_id in missing:
                    class_counts[cls_id] += 1

        per_class = {}
        for cid, name in enumerate(class_names):
            per_class[name] = {
                "class_id": cid,
                "count": class_counts.get(cid, 0),
            }

        return {
            "date": today,
            "total_violations": total_violations,
            "per_class": per_class,
        }

    # --------------------------------------------------------------- model-info

    @app.get("/model-info")
    def model_info():
        """Return model version, class names, input size, and training metrics.

        Reads metadata JSON files alongside the ONNX models. These are
        generated by export_model.py during the export process.
        """
        info = {
            "model_version": config.get("model_version", "unknown"),
            "ppe_model": _load_model_metadata("ppe_model"),
            "person_model": _load_model_metadata("person_model"),
        }
        return info

    # ------------------------------------------------------------------- stats

    @app.get("/stats")
    def stats():
        cpu = psutil.cpu_percent(interval=0.1)
        ram = psutil.virtual_memory().percent
        temp = _read_temp()
        svc_status, svc_uptime = _service_info()

        return {
            "cpu_percent": cpu,
            "ram_percent": ram,
            "temperature_c": temp,
            "service_status": svc_status,
            "service_uptime_seconds": svc_uptime,
            "inference_fps": round(shared_state.get_fps(), 1),
        }

    # --------------------------------------------------------------- service

    @app.post("/service/{action}")
    def service_action(action: str):
        if action not in ("start", "stop", "restart"):
            raise HTTPException(status_code=400, detail="action must be start, stop, or restart")
        try:
            subprocess.run(
                ["sudo", "systemctl", action, "haven-monitor"],
                check=True,
                capture_output=True,
                timeout=10,
            )
            return {"ok": True, "action": action}
        except subprocess.CalledProcessError as e:
            raise HTTPException(status_code=500, detail=e.stderr.decode())
        except subprocess.TimeoutExpired:
            raise HTTPException(status_code=504, detail="systemctl timed out")

    return app


# ------------------------------------------------------------------ helpers

def _load_model_metadata(model_key: str) -> dict:
    """Load metadata JSON for a model from the models directory.

    Looks for the metadata file next to the ONNX model referenced in config.
    """
    model_path_str = config.get(model_key)
    if not model_path_str:
        return {"error": f"'{model_key}' not configured"}

    model_path = Path(model_path_str)
    # Metadata file is the model path with _metadata.json suffix
    meta_path = model_path.with_name(model_path.stem + "_metadata.json")

    # Also try resolving relative to config file location
    if not meta_path.is_absolute():
        # Try common locations
        candidates = [
            meta_path,
            Path("haven-rpi-deployment/models") / meta_path.name,
        ]
    else:
        candidates = [meta_path]

    for candidate in candidates:
        try:
            if candidate.exists():
                with open(candidate) as f:
                    return json.load(f)
        except (json.JSONDecodeError, OSError) as e:
            log.warning("Failed to read metadata from %s: %s", candidate, e)

    return {"note": "metadata file not found"}


def _tail_jsonl(path: Path, limit: int, since_dt: datetime | None) -> list:
    """
    Read the last `limit` lines from a JSONL file efficiently.
    Optionally filter to records after `since_dt`.
    Seeks from end of file -- O(bytes read) not O(file size).
    """
    chunk_size = 8192
    records = []

    with open(path, "rb") as f:
        f.seek(0, 2)
        file_size = f.tell()
        pos = file_size
        buf = b""

        while pos > 0 and len(records) < limit:
            read_size = min(chunk_size, pos)
            pos -= read_size
            f.seek(pos)
            buf = f.read(read_size) + buf
            lines = buf.split(b"\n")
            # Keep incomplete first line for next iteration
            buf = lines[0]
            for line in reversed(lines[1:]):
                line = line.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if since_dt:
                    try:
                        ts = datetime.fromisoformat(record["timestamp"])
                        if ts <= since_dt:
                            continue
                    except (KeyError, ValueError):
                        pass
                records.append(record)
                if len(records) >= limit:
                    break

    return list(reversed(records))


def _read_temp() -> float | None:
    try:
        raw = Path("/sys/class/thermal/thermal_zone0/temp").read_text().strip()
        return round(int(raw) / 1000, 1)
    except Exception:
        return None


def _service_info() -> tuple[str, int | None]:
    """Return (status_string, uptime_seconds)."""
    try:
        result = subprocess.run(
            ["systemctl", "show", "haven-monitor",
             "--property=ActiveState,ActiveEnterTimestamp"],
            capture_output=True, text=True, timeout=5,
        )
        props = dict(line.split("=", 1) for line in result.stdout.strip().splitlines() if "=" in line)
        status = props.get("ActiveState", "unknown")
        ts_str = props.get("ActiveEnterTimestamp", "")
        uptime = None
        if ts_str and ts_str != "n/a":
            try:
                # systemd format: "Mon YYYY-MM-DD HH:MM:SS TZ"
                # Use psutil boot_time as fallback if parsing fails
                from dateutil import parser as dtparser
                enter_dt = dtparser.parse(ts_str)
                uptime = int((datetime.now(enter_dt.tzinfo) - enter_dt).total_seconds())
            except Exception:
                pass
        return status, uptime
    except Exception:
        return "unknown", None
