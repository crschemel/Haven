"""
Two-model violation detection pipeline.

Person detection (YOLOv8n COCO) runs first to find people in the frame.
PPE detection (Haven YOLO26n) runs second to find safety gear.

For each detected person, we check which PPE classes are present inside
their bounding box using *containment ratio* (not IoU). A PPE item is
considered "worn" by a person when >=50% of the PPE bbox falls inside the
person bbox.

Grace period: a person must be missing PPE for N consecutive frames
before flagging a violation. This reduces false positives from momentary
detection failures (motion blur, occlusion, etc.). Person tracking between
frames uses bbox IoU matching.

Per-class confidence: each PPE class can have its own detection threshold,
falling back to the global threshold if not specified.
"""

from datetime import datetime
from .utils import ONNXDetector

# All 5 PPE classes are required by default
REQUIRED_PPE_CLASSES = {0, 1, 2, 3, 4}  # Hardhat, Safety Vest, Gloves, Goggles, Boots

# Only detect persons (COCO class 0)
PERSON_CLASS_ID = 0

# Default IoU threshold for matching persons across frames
_PERSON_MATCH_IOU = 0.3


class ViolationDetector:
    def __init__(self, person_model_path, ppe_model_path, config,
                 quantized_person_model=None, quantized_ppe_model=None):
        conf = config.get("confidence_threshold", 0.45)
        nms = config.get("nms_threshold", 0.45)
        containment = config.get("containment_threshold", 0.5)

        # Per-class confidence thresholds for PPE detection.
        # The PPE detector runs at the minimum of all thresholds so we get
        # all candidate detections, then we filter per-class afterward.
        self.per_class_conf = {}
        per_class_raw = config.get("per_class_confidence", {})
        for k, v in per_class_raw.items():
            self.per_class_conf[int(k)] = float(v)
        self.global_conf = conf

        # Use the minimum threshold for the detector so we don't miss any
        # class-specific detections. Per-class filtering happens in postprocess.
        all_thresholds = list(self.per_class_conf.values()) + [conf]
        ppe_conf = min(all_thresholds)

        self.person_detector = ONNXDetector(
            person_model_path, conf_threshold=conf, nms_threshold=nms,
            quantized_model_path=quantized_person_model,
        )
        self.ppe_detector = ONNXDetector(
            ppe_model_path, conf_threshold=ppe_conf, nms_threshold=nms,
            quantized_model_path=quantized_ppe_model,
        )
        self.containment_threshold = containment
        self.required_ppe = set(config.get("required_ppe_classes", list(REQUIRED_PPE_CLASSES)))

        # Grace period: track consecutive missing-PPE frames per person
        self.grace_period = config.get("grace_period_frames", 3)
        # _person_tracks: list of {bbox, missing_counts: {class_id: int}}
        # Each entry tracks one person across frames via IoU matching.
        self._person_tracks = []

    def detect(self, frame):
        """
        Run full detection pipeline on a BGR frame.

        Returns:
            people       -- list of person detection dicts
            ppe_items    -- list of PPE detection dicts
            violations   -- list of violation dicts:
                           {person_bbox, missing_classes, timestamp}
        """
        people = self.person_detector.infer(frame, class_filter=[PERSON_CLASS_ID])
        raw_ppe = self.ppe_detector.infer(frame)

        # Apply per-class confidence filtering
        ppe_items = self._filter_per_class_confidence(raw_ppe)

        # Match current people to tracked persons from previous frame
        matched_tracks = self._match_persons(people)

        violations = []
        for person, track in zip(people, matched_tracks):
            found_classes = self._find_ppe_for_person(person["bbox"], ppe_items)
            missing = self.required_ppe - found_classes

            # Update grace period counters
            for cls_id in list(track["missing_counts"].keys()):
                if cls_id not in missing:
                    # Class is now detected; reset counter
                    track["missing_counts"][cls_id] = 0

            for cls_id in missing:
                track["missing_counts"][cls_id] = track["missing_counts"].get(cls_id, 0) + 1

            # Only flag classes that have been missing for grace_period consecutive frames
            confirmed_missing = sorted(
                cls_id for cls_id in missing
                if track["missing_counts"].get(cls_id, 0) >= self.grace_period
            )

            if confirmed_missing:
                violations.append({
                    "person_bbox": person["bbox"],
                    "missing_classes": confirmed_missing,
                    "timestamp": datetime.now(),
                })

        # Store current tracks for next frame
        self._person_tracks = matched_tracks

        return people, ppe_items, violations

    def _filter_per_class_confidence(self, detections):
        """Filter detections using per-class confidence thresholds."""
        if not self.per_class_conf:
            return detections

        filtered = []
        for det in detections:
            cid = det["class_id"]
            threshold = self.per_class_conf.get(cid, self.global_conf)
            if det["confidence"] >= threshold:
                filtered.append(det)
        return filtered

    def _match_persons(self, people):
        """Match detected persons to existing tracks using bbox IoU.

        Returns a list of track dicts (one per person, same order as people).
        Unmatched persons get a fresh track. Efficient O(N*M) matching where
        N and M are typically small (few people per frame).
        """
        if not self._person_tracks or not people:
            # No prior tracks or no current people: create fresh tracks
            return [{"bbox": p["bbox"], "missing_counts": {}} for p in people]

        # Compute IoU matrix between current people and previous tracks
        matched_tracks = []
        used_tracks = set()

        for person in people:
            best_iou = 0.0
            best_idx = -1
            for i, track in enumerate(self._person_tracks):
                if i in used_tracks:
                    continue
                iou = self._bbox_iou(person["bbox"], track["bbox"])
                if iou > best_iou:
                    best_iou = iou
                    best_idx = i

            if best_iou >= _PERSON_MATCH_IOU and best_idx >= 0:
                # Reuse existing track with its counters
                track = self._person_tracks[best_idx]
                track["bbox"] = person["bbox"]  # Update position
                matched_tracks.append(track)
                used_tracks.add(best_idx)
            else:
                # New person: fresh track
                matched_tracks.append({"bbox": person["bbox"], "missing_counts": {}})

        return matched_tracks

    def _find_ppe_for_person(self, person_bbox, ppe_items):
        """
        Return set of PPE class IDs whose bboxes are sufficiently
        contained within the person bbox.
        """
        found = set()
        for item in ppe_items:
            ratio = self._containment_ratio(item["bbox"], person_bbox)
            if ratio >= self.containment_threshold:
                found.add(item["class_id"])
        return found

    def _containment_ratio(self, ppe_bbox, person_bbox):
        """
        Fraction of ppe_bbox area that overlaps with person_bbox.

        Returns a value in [0, 1]. A PPE item worn by a person will have
        most of its bbox inside the person bbox, giving a high ratio even
        though the two boxes are very different sizes (which would give a
        low IoU).
        """
        px1, py1, px2, py2 = person_bbox
        bx1, by1, bx2, by2 = ppe_bbox

        ix1 = max(bx1, px1)
        iy1 = max(by1, py1)
        ix2 = min(bx2, px2)
        iy2 = min(by2, py2)

        if ix2 <= ix1 or iy2 <= iy1:
            return 0.0

        intersection = (ix2 - ix1) * (iy2 - iy1)
        ppe_area = (bx2 - bx1) * (by2 - by1)

        if ppe_area <= 0:
            return 0.0

        return intersection / ppe_area

    @staticmethod
    def _bbox_iou(box_a, box_b):
        """Compute IoU between two [x1, y1, x2, y2] bounding boxes."""
        x1 = max(box_a[0], box_b[0])
        y1 = max(box_a[1], box_b[1])
        x2 = min(box_a[2], box_b[2])
        y2 = min(box_a[3], box_b[3])

        if x2 <= x1 or y2 <= y1:
            return 0.0

        intersection = (x2 - x1) * (y2 - y1)
        area_a = (box_a[2] - box_a[0]) * (box_a[3] - box_a[1])
        area_b = (box_b[2] - box_b[0]) * (box_b[3] - box_b[1])

        return intersection / (area_a + area_b - intersection + 1e-6)
