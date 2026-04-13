"""
Violation alerting: file logging + webhook notifications.

Violations are tracked as *events* — a continuous span of time where a given
person (identified by a coarse location grid key) is missing the same set of
PPE. One JSONL entry is written per event when the event closes (i.e. when that
person+PPE combo hasn't been seen for `event_timeout_seconds`). This prevents
the log from filling with hundreds of duplicate entries for the same ongoing
violation.

Webhooks are still throttled by `cooldown_seconds` and fire on event START.
"""

import json
import logging
import time
from datetime import datetime
from pathlib import Path

import requests

log = logging.getLogger(__name__)


class ViolationHandler:
    def __init__(self, config):
        alerts_cfg = config.get("alerts", {})
        logging_cfg = config.get("logging", {})

        self.webhook_url = alerts_cfg.get("webhook_url")
        self.cooldown_seconds = alerts_cfg.get("cooldown_seconds", 60)
        self.event_timeout_seconds = alerts_cfg.get("event_timeout_seconds", 5)

        log_file = logging_cfg.get("log_file", "/var/log/haven-monitor/violations.jsonl")
        self.log_path = Path(log_file)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

        # Active events: (person_grid_key, frozenset(missing_classes)) → event dict
        # Event dict: { start_time, last_seen (monotonic), missing_classes, person_bbox }
        self._active_events: dict[tuple, dict] = {}

        # Webhook cooldown: person_grid_key → last webhook time (wall clock)
        self._last_webhook: dict[tuple, float] = {}

    # ------------------------------------------------------------------ #
    #  Public interface                                                    #
    # ------------------------------------------------------------------ #

    def handle(self, violation):
        """
        Called once per frame for each detected violation.
        Updates or creates an active event. Fires webhook on new event start.
        Sweeps expired events and writes them to the log.
        """
        person_key = self._person_key(violation["person_bbox"])
        event_key = (person_key, frozenset(violation["missing_classes"]))
        now_mono = time.monotonic()

        if event_key in self._active_events:
            # Ongoing event — just refresh the heartbeat
            self._active_events[event_key]["last_seen"] = now_mono
            # Keep the most recent bbox so the logged position is accurate
            self._active_events[event_key]["person_bbox"] = violation["person_bbox"]
        else:
            # New event starting
            self._active_events[event_key] = {
                "start_time": violation["timestamp"],
                "last_seen": now_mono,
                "missing_classes": violation["missing_classes"],
                "person_bbox": violation["person_bbox"],
            }
            log.warning(
                "Violation event started — missing: %s",
                ", ".join(self._class_names(violation["missing_classes"])),
            )
            # Fire webhook on event start (subject to cooldown)
            self._maybe_send_webhook(violation, person_key)

        # Close any events that haven't been seen recently
        self._sweep_expired_events()

    def flush(self):
        """
        Force-close all open events. Call this on shutdown so violations that
        are still active when the process exits are written to the log.
        """
        for ev in list(self._active_events.values()):
            self._write_log(ev)
        self._active_events.clear()
        log.info("ViolationHandler flushed %d open events.", len(self._active_events))

    # ------------------------------------------------------------------ #
    #  Internal helpers                                                    #
    # ------------------------------------------------------------------ #

    def _sweep_expired_events(self):
        """Close and log any events that haven't been updated recently."""
        now_mono = time.monotonic()
        expired = [
            k for k, ev in self._active_events.items()
            if now_mono - ev["last_seen"] > self.event_timeout_seconds
        ]
        for k in expired:
            ev = self._active_events.pop(k)
            self._write_log(ev)
            log.info(
                "Violation event closed — missing: %s, duration: %.1fs",
                ", ".join(self._class_names(ev["missing_classes"])),
                (datetime.now() - ev["start_time"]).total_seconds(),
            )

    def _write_log(self, event):
        """Write one JSONL record for a completed violation event."""
        from .utils import CLASS_NAMES_PPE
        duration = round((datetime.now() - event["start_time"]).total_seconds(), 1)
        missing_names = [
            CLASS_NAMES_PPE[c] for c in event["missing_classes"]
            if c < len(CLASS_NAMES_PPE)
        ]
        record = {
            "timestamp": event["start_time"].isoformat(),
            "duration_seconds": duration,
            "person_bbox": [round(v, 1) for v in event["person_bbox"]],
            "missing_ppe_ids": list(event["missing_classes"]),
            "missing_ppe_names": missing_names,
        }
        try:
            with open(self.log_path, "a") as f:
                f.write(json.dumps(record) + "\n")
        except OSError as e:
            log.error("Failed to write violation log: %s", e)

    def _maybe_send_webhook(self, violation, person_key):
        """Send webhook if cooldown has elapsed for this person location."""
        if not self.webhook_url:
            return
        now = time.time()
        if now - self._last_webhook.get(person_key, 0) >= self.cooldown_seconds:
            self._last_webhook[person_key] = now
            self._send_webhook(violation)

    def _send_webhook(self, violation):
        payload = {
            "event": "ppe_violation",
            "timestamp": violation["timestamp"].isoformat(),
            "missing_ppe": self._class_names(violation["missing_classes"]),
            "person_bbox": [round(v, 1) for v in violation["person_bbox"]],
        }
        try:
            resp = requests.post(self.webhook_url, json=payload, timeout=5)
            resp.raise_for_status()
            log.info("Webhook sent: %s", payload["missing_ppe"])
        except Exception as e:
            log.warning("Webhook failed: %s", e)

    def _class_names(self, class_ids):
        from .utils import CLASS_NAMES_PPE
        return [CLASS_NAMES_PPE[c] for c in class_ids if c < len(CLASS_NAMES_PPE)]

    def _person_key(self, bbox):
        """
        Coarse grid key based on person bbox center (50px cells).
        Stable across minor bbox jitter between frames.
        """
        cx = round((bbox[0] + bbox[2]) / 2 / 50) * 50
        cy = round((bbox[1] + bbox[3]) / 2 / 50) * 50
        return (cx, cy)
