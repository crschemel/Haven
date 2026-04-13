"""
Haven PPE Monitor — main entry point.

Usage:
    python -m inference.main /path/to/config.yaml
    python inference/main.py /path/to/config.yaml
"""

import logging
import signal
import sys
import threading
import time
from pathlib import Path

import cv2
import yaml

from .alerting import ViolationHandler
from .camera_stream import CameraStream
from .shared_state import SharedState
from .utils import draw_detections
from .violation_detector import ViolationDetector

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
log = logging.getLogger("haven")


def load_config(config_path):
    with open(config_path) as f:
        return yaml.safe_load(f)


def resolve_model_path(config_path, model_key, config):
    """Resolve model path relative to config file location if not absolute."""
    raw = config.get(model_key)
    if raw is None:
        raise ValueError(f"Config missing '{model_key}'")
    p = Path(raw)
    if not p.is_absolute():
        p = Path(config_path).parent / p
    if not p.exists():
        raise FileNotFoundError(f"Model not found: {p}")
    return p


def start_api(shared, config):
    """Start the FastAPI server in a daemon thread. Returns immediately."""
    api_cfg = config.get("api", {})
    if not api_cfg.get("enabled", True):
        log.info("API disabled in config.")
        return

    port = api_cfg.get("port", 8765)

    try:
        import uvicorn
        from .api import create_app
        app = create_app(shared, config)

        def _run():
            try:
                uvicorn.run(app, host="0.0.0.0", port=port, log_level="warning")
            except Exception as e:
                log.error("API thread crashed: %s", e)

        t = threading.Thread(target=_run, daemon=True, name="haven-api")
        t.start()
        log.info("Haven API started on port %d", port)
    except ImportError:
        log.warning("fastapi/uvicorn not installed — API disabled. Run: pip install fastapi uvicorn[standard]")


def main(config_path):
    config = load_config(config_path)

    person_model = resolve_model_path(config_path, "person_model", config)
    ppe_model = resolve_model_path(config_path, "ppe_model", config)

    # Resolve quantized model paths if configured
    quantized_person = config.get("quantized_person_model")
    quantized_ppe = config.get("quantized_ppe_model")
    if quantized_person:
        p = Path(quantized_person)
        if not p.is_absolute():
            p = Path(config_path).parent / p
        quantized_person = p if p.exists() else None
    if quantized_ppe:
        p = Path(quantized_ppe)
        if not p.is_absolute():
            p = Path(config_path).parent / p
        quantized_ppe = p if p.exists() else None

    log.info("Loading models...")
    detector = ViolationDetector(
        person_model, ppe_model, config,
        quantized_person_model=quantized_person,
        quantized_ppe_model=quantized_ppe,
    )
    log.info("Models loaded.")

    camera = CameraStream(config)
    alerter = ViolationHandler(config)
    shared = SharedState()

    # Start API thread before entering inference loop
    start_api(shared, config)

    target_fps = config.get("inference_fps", 10)
    frame_interval = 1.0 / max(target_fps, 1)
    display = config.get("display", False)

    # Graceful shutdown on SIGINT / SIGTERM
    running = [True]
    def _stop(sig, frame):
        log.info("Shutting down...")
        running[0] = False
    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)

    log.info("Haven PPE Monitor running at %d FPS. Press Ctrl+C to stop.", target_fps)

    last_frame_time = 0.0
    fps_counter = 0
    fps_timer = time.time()

    while running[0]:
        # FPS throttle
        now = time.time()
        elapsed = now - last_frame_time
        if elapsed < frame_interval:
            time.sleep(frame_interval - elapsed)
        last_frame_time = time.time()

        try:
            frame = camera.get_frame()
        except RuntimeError as e:
            log.error("Camera error: %s", e)
            break

        people, ppe_items, violations = detector.detect(frame)

        for v in violations:
            alerter.handle(v)
            from .utils import CLASS_NAMES_PPE
            missing = [CLASS_NAMES_PPE[c] for c in v["missing_classes"] if c < len(CLASS_NAMES_PPE)]
            log.warning("VIOLATION — missing: %s", ", ".join(missing))

        # Always draw and encode for the API stream (and optionally display)
        annotated = draw_detections(frame, people, ppe_items, violations)
        _, jpeg = cv2.imencode(".jpg", annotated, [cv2.IMWRITE_JPEG_QUALITY, 80])
        shared.set_frame(jpeg.tobytes())

        # Update actual FPS in shared state every second
        fps_counter += 1
        if time.time() - fps_timer >= 1.0:
            shared.set_fps(fps_counter / (time.time() - fps_timer))
            fps_counter = 0
            fps_timer = time.time()

        if display:
            cv2.imshow("Haven PPE Monitor", annotated)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

    alerter.flush()
    camera.release()
    if display:
        cv2.destroyAllWindows()
    log.info("Haven PPE Monitor stopped.")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(f"Usage: python {sys.argv[0]} <config.yaml>")
        sys.exit(1)
    main(sys.argv[1])
