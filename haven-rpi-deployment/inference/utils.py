"""
ONNX inference wrapper for Haven PPE deployment.
Handles all preprocessing (resize, normalize, BGR->RGB, NCHW transpose)
and postprocessing (decode boxes, NMS) for YOLO-format ONNX models.

Features:
  - Automatic detection of end2end (NMS-baked) vs raw YOLO output formats
  - Model warm-up on initialization to avoid cold-start latency spike
  - Support for INT8 quantized ONNX models with automatic fallback to FP32
"""

import logging
import numpy as np
import cv2
import onnxruntime as ort

log = logging.getLogger(__name__)

CLASS_NAMES_PPE = ["Hardhat", "Safety Vest", "Gloves", "Goggles", "Boots"]
CLASS_COLORS = {
    0: (0, 255, 0),    # Hardhat - green
    1: (255, 165, 0),  # Safety Vest - orange
    2: (255, 0, 255),  # Gloves - magenta
    3: (0, 255, 255),  # Goggles - cyan
    4: (255, 255, 0),  # Boots - yellow
}

# Number of dummy inference passes for warm-up
_WARMUP_PASSES = 2


class ONNXDetector:
    """
    Lightweight ONNX Runtime detector for YOLO-format models.
    Works with both YOLOv8n (person) and YOLO26n (PPE) exports.

    Supports loading INT8 quantized ONNX models. Pass the quantized model
    path to prefer it; if loading fails, falls back to the primary model path.
    """

    def __init__(self, model_path, conf_threshold=0.45, nms_threshold=0.45,
                 input_size=640, quantized_model_path=None):
        self.conf_threshold = conf_threshold
        self.nms_threshold = nms_threshold
        self.input_size = input_size

        # Try quantized model first if provided
        loaded_path = self._load_model(model_path, quantized_model_path)
        log.info("Loaded ONNX model: %s", loaded_path)

        self.input_name = self.session.get_inputs()[0].name

        # Derive number of classes from output shape: (1, 4+nc, anchors) or (1, max_det, 6)
        out_shape = self.session.get_outputs()[0].shape
        self.num_classes = out_shape[1] - 4

        # Warm up the model to avoid cold-start latency spike on first real frame.
        # ONNX Runtime performs graph optimization and memory allocation lazily,
        # so the first inference pass is significantly slower.
        self._warmup()

    def _load_model(self, model_path, quantized_model_path=None):
        """Load ONNX model, preferring quantized version if available."""
        if quantized_model_path:
            try:
                from pathlib import Path
                q_path = Path(quantized_model_path)
                if q_path.exists():
                    self.session = ort.InferenceSession(
                        str(q_path),
                        providers=["CPUExecutionProvider"],
                    )
                    log.info("Using INT8 quantized model: %s", q_path)
                    return str(q_path)
                else:
                    log.warning("Quantized model not found at %s, falling back to FP32", q_path)
            except Exception as e:
                log.warning("Failed to load quantized model: %s. Falling back to FP32.", e)

        self.session = ort.InferenceSession(
            str(model_path),
            providers=["CPUExecutionProvider"],
        )
        return str(model_path)

    def _warmup(self):
        """Run dummy inference passes to warm up the ONNX session.

        This triggers lazy graph optimizations and memory allocations so
        the first real frame doesn't suffer a latency spike.
        """
        dummy = np.zeros((1, 3, self.input_size, self.input_size), dtype=np.float32)
        for _ in range(_WARMUP_PASSES):
            self.session.run(None, {self.input_name: dummy})
        log.info("Model warm-up complete (%d passes)", _WARMUP_PASSES)

    def preprocess(self, frame):
        """BGR numpy frame -> (1, 3, H, W) float32 tensor normalized to [0, 1]."""
        img = cv2.resize(frame, (self.input_size, self.input_size))
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        img = img.astype(np.float32) / 255.0
        img = img.transpose(2, 0, 1)        # HWC -> CHW
        img = np.expand_dims(img, axis=0)   # CHW -> NCHW
        return img

    def postprocess(self, raw_output, orig_h, orig_w, class_filter=None):
        """
        Parse raw ONNX output into detection dicts.

        Handles two export formats automatically:

        1. End2end / NMS-baked (YOLO26n): shape (1, max_det, 6)
           Values: [x1, y1, x2, y2, confidence, class_id] in input-size coords.
           NMS already applied -- just filter and scale.

        2. Standard raw (YOLOv8n): shape (1, 4+nc, num_anchors)
           Values: [cx, cy, w, h, class_scores...] in input-size coords.
           Requires argmax + NMS.

        Returns list of {'bbox': [x1,y1,x2,y2], 'confidence': float, 'class_id': int}
        """
        output = raw_output[0]  # (1, A, B) or (1, B, A) depending on format
        scale_x = orig_w / self.input_size
        scale_y = orig_h / self.input_size

        # Detect format by last dimension
        if output.shape[2] == 6:
            # --- End2end format: (1, max_det, 6) ---
            dets = output[0]  # (max_det, 6)
            x1s, y1s, x2s, y2s = dets[:, 0], dets[:, 1], dets[:, 2], dets[:, 3]
            confidences = dets[:, 4]
            class_ids = dets[:, 5].astype(int)

            mask = confidences >= self.conf_threshold
            if class_filter is not None:
                mask &= np.isin(class_ids, class_filter)

            x1s, y1s, x2s, y2s = x1s[mask], y1s[mask], x2s[mask], y2s[mask]
            confidences = confidences[mask]
            class_ids = class_ids[mask]

            if len(confidences) == 0:
                return []

            return [
                {
                    "bbox": [
                        float(x1s[i]) * scale_x,
                        float(y1s[i]) * scale_y,
                        float(x2s[i]) * scale_x,
                        float(y2s[i]) * scale_y,
                    ],
                    "confidence": float(confidences[i]),
                    "class_id": int(class_ids[i]),
                }
                for i in range(len(confidences))
            ]

        else:
            # --- Standard raw format: (1, 4+nc, num_anchors) ---
            preds = output[0].T  # (num_anchors, 4+nc)

            boxes_cxcywh = preds[:, :4]
            class_scores = preds[:, 4:]

            class_ids = np.argmax(class_scores, axis=1)
            confidences = np.max(class_scores, axis=1)

            mask = confidences >= self.conf_threshold
            if class_filter is not None:
                mask &= np.isin(class_ids, class_filter)

            boxes_cxcywh = boxes_cxcywh[mask]
            confidences = confidences[mask]
            class_ids = class_ids[mask]

            if len(boxes_cxcywh) == 0:
                return []

            cx, cy, w, h = (boxes_cxcywh[:, 0], boxes_cxcywh[:, 1],
                            boxes_cxcywh[:, 2], boxes_cxcywh[:, 3])
            x1 = (cx - w / 2) * scale_x
            y1 = (cy - h / 2) * scale_y
            x2 = (cx + w / 2) * scale_x
            y2 = (cy + h / 2) * scale_y

            xyxy = np.stack([x1, y1, x2, y2], axis=1)

            indices = cv2.dnn.NMSBoxes(
                xyxy.tolist(),
                confidences.tolist(),
                self.conf_threshold,
                self.nms_threshold,
            )
            if len(indices) == 0:
                return []
            indices = [int(i) for i in np.array(indices).flatten()]

            return [
                {
                    "bbox": [float(v) for v in xyxy[i]],
                    "confidence": float(confidences[i]),
                    "class_id": int(class_ids[i]),
                }
                for i in indices
            ]

    def infer(self, frame, class_filter=None):
        """Run full inference pipeline on a BGR frame."""
        orig_h, orig_w = frame.shape[:2]
        tensor = self.preprocess(frame)
        raw = self.session.run(None, {self.input_name: tensor})
        return self.postprocess(raw, orig_h, orig_w, class_filter)


def draw_detections(frame, people, ppe_detections, violations):
    """
    Draw bounding boxes and violation annotations on a frame.
    Returns annotated copy of frame.
    """
    out = frame.copy()

    # Draw person boxes
    for det in people:
        x1, y1, x2, y2 = [int(v) for v in det["bbox"]]
        cv2.rectangle(out, (x1, y1), (x2, y2), (0, 0, 255), 2)
        cv2.putText(out, f"person {det['confidence']:.2f}", (x1, y1 - 6),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 1)

    # Draw PPE boxes
    for det in ppe_detections:
        x1, y1, x2, y2 = [int(v) for v in det["bbox"]]
        cid = det["class_id"]
        color = CLASS_COLORS.get(cid, (200, 200, 200))
        label = CLASS_NAMES_PPE[cid] if cid < len(CLASS_NAMES_PPE) else str(cid)
        cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
        cv2.putText(out, f"{label} {det['confidence']:.2f}", (x1, y1 - 6),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1)

    # Draw violation overlays
    for v in violations:
        x1, y1, x2, y2 = [int(c) for c in v["person_bbox"]]
        cv2.rectangle(out, (x1, y1), (x2, y2), (0, 0, 255), 3)
        missing_names = [CLASS_NAMES_PPE[c] for c in v["missing_classes"]
                         if c < len(CLASS_NAMES_PPE)]
        label = "VIOLATION: missing " + ", ".join(missing_names)
        cv2.putText(out, label, (x1, max(y1 - 10, 10)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 255), 2)

    return out
