"""
Thread-safe shared state between the inference loop and the API thread.

The inference loop writes frames and stats here.
The API thread reads from here to serve MJPEG and /stats.
No polling or blocking between the two — the frame_event lets
MJPEG streamers sleep until a new frame is available.
"""

import threading


class SharedState:
    def __init__(self):
        self._lock = threading.Lock()
        self._frame_jpeg: bytes = b""
        self.frame_event = threading.Event()
        self._inference_fps: float = 0.0

    # --- Frame ---

    def set_frame(self, jpeg_bytes: bytes):
        """Called by inference loop each cycle."""
        with self._lock:
            self._frame_jpeg = jpeg_bytes
        self.frame_event.set()

    def get_frame(self) -> bytes:
        """Called by MJPEG streamer. Returns latest frame bytes."""
        with self._lock:
            return self._frame_jpeg

    # --- FPS ---

    def set_fps(self, fps: float):
        with self._lock:
            self._inference_fps = fps

    def get_fps(self) -> float:
        with self._lock:
            return self._inference_fps
