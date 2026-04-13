"""
Camera stream abstraction.

On Raspberry Pi: uses picamera2 (installed via apt, not pip).
Fallback for testing on non-RPi hardware: uses OpenCV webcam.

picamera2 NOTE: must be installed via:
    sudo apt-get install python3-picamera2
and the venv must be created with --system-site-packages so it can
access the system picamera2 installation.
"""

import logging

import cv2
import numpy as np

log = logging.getLogger(__name__)


class CameraStream:
    def __init__(self, config):
        cam_cfg = config.get("camera", {})
        self.width = cam_cfg.get("resolution", [1280, 720])[0]
        self.height = cam_cfg.get("resolution", [1280, 720])[1]
        self.fps = cam_cfg.get("fps", 30)
        self._backend = None
        self._cap = None

        self._init_camera()

    def _init_camera(self):
        # Try picamera2 first (Raspberry Pi)
        try:
            from picamera2 import Picamera2
            self._picam = Picamera2()
            cfg = self._picam.create_preview_configuration(
                main={"format": "BGR888", "size": (self.width, self.height)}
            )
            self._picam.configure(cfg)
            self._picam.start()
            self._backend = "picamera2"
            log.info("Camera: picamera2 (%dx%d)", self.width, self.height)
        except (ImportError, Exception) as e:
            log.info("picamera2 not available (%s), falling back to OpenCV webcam", e)
            self._cap = cv2.VideoCapture(0)
            self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
            self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
            self._cap.set(cv2.CAP_PROP_FPS, self.fps)
            if not self._cap.isOpened():
                raise RuntimeError("No camera found (picamera2 and OpenCV both failed)")
            self._backend = "opencv"
            log.info("Camera: OpenCV webcam (%dx%d)", self.width, self.height)

    def get_frame(self):
        """Return a BGR numpy frame."""
        if self._backend == "picamera2":
            return self._picam.capture_array()
        else:
            ret, frame = self._cap.read()
            if not ret:
                raise RuntimeError("Failed to read frame from webcam")
            return frame

    def release(self):
        if self._backend == "picamera2" and self._picam:
            self._picam.stop()
        elif self._cap:
            self._cap.release()
