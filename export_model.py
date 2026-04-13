"""
Haven Model Export Script

Exports the trained YOLO26n PPE model and YOLOv8n person detector to ONNX
format for deployment on Raspberry Pi.

Features:
  - Standard FP32 ONNX export
  - Optional INT8 quantization via --quantize flag
  - Post-export benchmarking (10 inference passes, reports avg latency)
  - Model versioning: metadata JSON includes training metrics, export date, quantization status

Run on the Linux server:
    source /opt/ml/venv/bin/activate
    cd /mnt/nvme/ml/Project_Haven
    python export_model.py [--quantize] [--ppe-weights PATH] [--output-dir PATH]
"""

import argparse
import json
import time
from datetime import datetime
from pathlib import Path

import numpy as np

PPE_CLASS_NAMES = ["Hardhat", "Safety Vest", "Gloves", "Goggles", "Boots"]

# Default paths (adjust for your training run)
DEFAULT_PPE_WEIGHTS = "/mnt/nvme/ml/Project_Haven/Haven/v2/ppe_v2/weights/best.pt"
DEFAULT_PERSON_MODEL = "yolov8n.pt"
DEFAULT_OUTPUT_DIR = "/mnt/nvme/ml/Project_Haven/haven-rpi-deployment/models"


def parse_args():
    parser = argparse.ArgumentParser(
        description="Export Haven PPE and person detection models to ONNX"
    )
    parser.add_argument(
        "--ppe-weights", default=DEFAULT_PPE_WEIGHTS,
        help=f"Path to trained PPE model weights (default: {DEFAULT_PPE_WEIGHTS})"
    )
    parser.add_argument(
        "--person-model", default=DEFAULT_PERSON_MODEL,
        help=f"Person detector model name or path (default: {DEFAULT_PERSON_MODEL})"
    )
    parser.add_argument(
        "--output-dir", default=DEFAULT_OUTPUT_DIR,
        help=f"Output directory for exported models (default: {DEFAULT_OUTPUT_DIR})"
    )
    parser.add_argument(
        "--quantize", action="store_true",
        help="Also export INT8 quantized versions of the models"
    )
    parser.add_argument(
        "--imgsz", type=int, default=640,
        help="Input image size for export (default: 640)"
    )
    parser.add_argument(
        "--training-results", default=None,
        help="Path to training results.csv to embed metrics in metadata"
    )
    return parser.parse_args()


def load_training_metrics(results_csv_path: str | None) -> dict:
    """Parse the last row of a training results.csv to extract final metrics."""
    if not results_csv_path:
        return {}

    results_path = Path(results_csv_path)
    if not results_path.exists():
        print(f"  WARNING: training results not found at {results_path}")
        return {}

    import csv
    with open(results_path, newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    if not rows:
        return {}

    last = rows[-1]
    metrics = {}
    key_map = {
        "metrics/mAP50(B)": "mAP50",
        "metrics/mAP50-95(B)": "mAP50_95",
        "metrics/precision(B)": "precision",
        "metrics/recall(B)": "recall",
        "epoch": "epochs_trained",
    }
    for csv_key, meta_key in key_map.items():
        csv_key = csv_key.strip()
        for k in last:
            if k.strip() == csv_key:
                try:
                    val = float(last[k].strip())
                    metrics[meta_key] = round(val, 5) if meta_key != "epochs_trained" else int(val)
                except (ValueError, AttributeError):
                    pass
                break

    return metrics


def benchmark_model(onnx_path: Path, input_size: int, num_runs: int = 10) -> float:
    """Run inference benchmark and return average latency in ms."""
    import onnxruntime as ort

    sess = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    inp = sess.get_inputs()[0]
    dummy = np.zeros((1, 3, input_size, input_size), dtype=np.float32)

    # Warm-up
    for _ in range(2):
        sess.run(None, {inp.name: dummy})

    # Benchmark
    times = []
    for _ in range(num_runs):
        t0 = time.perf_counter()
        sess.run(None, {inp.name: dummy})
        t1 = time.perf_counter()
        times.append((t1 - t0) * 1000)

    avg_ms = sum(times) / len(times)
    return avg_ms


def quantize_onnx(input_path: Path, output_path: Path):
    """Apply INT8 dynamic quantization to an ONNX model.

    Uses onnxruntime's built-in quantization which is compatible with
    the CPUExecutionProvider used on Raspberry Pi.
    """
    try:
        from onnxruntime.quantization import quantize_dynamic, QuantType
    except ImportError:
        print("  ERROR: onnxruntime-quantization not available.")
        print("  Install with: pip install onnxruntime")
        return False

    quantize_dynamic(
        model_input=str(input_path),
        model_output=str(output_path),
        weight_type=QuantType.QInt8,
    )
    return True


def export_ppe_model(args) -> Path | None:
    print("=" * 60)
    print("Exporting Haven PPE model (YOLO26n) to ONNX...")
    print("=" * 60)

    from ultralytics import YOLO

    ppe_weights = Path(args.ppe_weights)
    output_dir = Path(args.output_dir)

    model = YOLO(str(ppe_weights))
    model.export(
        format="onnx",
        imgsz=args.imgsz,
        simplify=True,
        opset=12,
        dynamic=False,
    )
    onnx_src = Path(str(ppe_weights).replace(".pt", ".onnx"))
    onnx_dst = output_dir / "ppe_model.onnx"
    onnx_dst.parent.mkdir(parents=True, exist_ok=True)
    onnx_src.rename(onnx_dst)
    print(f"  Saved: {onnx_dst} ({onnx_dst.stat().st_size / 1e6:.1f} MB)")

    # Benchmark
    avg_ms = benchmark_model(onnx_dst, args.imgsz)
    print(f"  Benchmark (FP32): {avg_ms:.1f} ms avg over 10 runs")

    # Load training metrics
    training_metrics = load_training_metrics(args.training_results)

    # Write metadata with versioning info
    metadata = {
        "model": "haven-ppe",
        "architecture": "YOLO26n",
        "input_size": args.imgsz,
        "num_classes": len(PPE_CLASS_NAMES),
        "class_names": PPE_CLASS_NAMES,
        "source": str(ppe_weights),
        "export_date": datetime.now().isoformat(),
        "quantized": False,
        "benchmark_ms_fp32": round(avg_ms, 1),
        "training_metrics": training_metrics,
    }
    meta_path = output_dir / "ppe_model_metadata.json"
    with open(meta_path, "w") as f:
        json.dump(metadata, f, indent=2)
    print(f"  Metadata: {meta_path}")

    # INT8 quantization
    if args.quantize:
        print("  Quantizing to INT8...")
        q_dst = output_dir / "ppe_model_int8.onnx"
        if quantize_onnx(onnx_dst, q_dst):
            print(f"  Saved: {q_dst} ({q_dst.stat().st_size / 1e6:.1f} MB)")
            q_avg_ms = benchmark_model(q_dst, args.imgsz)
            print(f"  Benchmark (INT8): {q_avg_ms:.1f} ms avg over 10 runs")
            speedup = avg_ms / q_avg_ms if q_avg_ms > 0 else 0
            print(f"  Speedup: {speedup:.2f}x")

            # Write quantized metadata
            q_metadata = {**metadata, "quantized": True, "benchmark_ms_int8": round(q_avg_ms, 1)}
            q_meta_path = output_dir / "ppe_model_int8_metadata.json"
            with open(q_meta_path, "w") as f:
                json.dump(q_metadata, f, indent=2)

    return onnx_dst


def export_person_model(args) -> Path | None:
    print()
    print("=" * 60)
    print("Exporting YOLOv8n person detector to ONNX...")
    print("=" * 60)

    from ultralytics import YOLO

    output_dir = Path(args.output_dir)

    model = YOLO(args.person_model)
    model.export(
        format="onnx",
        imgsz=args.imgsz,
        simplify=True,
        opset=12,
        dynamic=False,
    )
    onnx_src = Path(args.person_model.replace(".pt", ".onnx"))
    onnx_dst = output_dir / "person_model.onnx"
    onnx_src.rename(onnx_dst)
    print(f"  Saved: {onnx_dst} ({onnx_dst.stat().st_size / 1e6:.1f} MB)")

    # Benchmark
    avg_ms = benchmark_model(onnx_dst, args.imgsz)
    print(f"  Benchmark (FP32): {avg_ms:.1f} ms avg over 10 runs")

    metadata = {
        "model": "yolov8n-coco-person",
        "architecture": "YOLOv8n",
        "input_size": args.imgsz,
        "num_classes": 80,
        "person_class_id": 0,
        "note": "Only class 0 (person) is used at inference time",
        "export_date": datetime.now().isoformat(),
        "quantized": False,
        "benchmark_ms_fp32": round(avg_ms, 1),
        "training_metrics": {},
    }
    meta_path = output_dir / "person_model_metadata.json"
    with open(meta_path, "w") as f:
        json.dump(metadata, f, indent=2)
    print(f"  Metadata: {meta_path}")

    # INT8 quantization
    if args.quantize:
        print("  Quantizing to INT8...")
        q_dst = output_dir / "person_model_int8.onnx"
        if quantize_onnx(onnx_dst, q_dst):
            print(f"  Saved: {q_dst} ({q_dst.stat().st_size / 1e6:.1f} MB)")
            q_avg_ms = benchmark_model(q_dst, args.imgsz)
            print(f"  Benchmark (INT8): {q_avg_ms:.1f} ms avg over 10 runs")
            speedup = avg_ms / q_avg_ms if q_avg_ms > 0 else 0
            print(f"  Speedup: {speedup:.2f}x")

            q_metadata = {**metadata, "quantized": True, "benchmark_ms_int8": round(q_avg_ms, 1)}
            q_meta_path = output_dir / "person_model_int8_metadata.json"
            with open(q_meta_path, "w") as f:
                json.dump(q_metadata, f, indent=2)

    return onnx_dst


def verify_exports(ppe_path, person_path, input_size):
    print()
    print("=" * 60)
    print("Verifying ONNX exports...")
    print("=" * 60)

    import onnxruntime as ort

    for label, path in [("PPE model", ppe_path), ("Person model", person_path)]:
        if path is None:
            print(f"  {label}: SKIPPED (export failed)")
            continue
        sess = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
        inp = sess.get_inputs()[0]
        out = sess.get_outputs()[0]
        dummy = np.zeros(inp.shape, dtype=np.float32)
        result = sess.run(None, {inp.name: dummy})
        print(f"  {label}: input={inp.shape}  output={result[0].shape}  OK")


if __name__ == "__main__":
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    ppe_path = export_ppe_model(args)
    person_path = export_person_model(args)
    verify_exports(ppe_path, person_path, args.imgsz)

    print()
    print("=" * 60)
    print("Export complete.")
    print(f"Models saved to: {output_dir}")
    if args.quantize:
        print("INT8 quantized models also exported.")
        print("To use INT8 on RPi, set quantized_ppe_model / quantized_person_model in config.")
    print("=" * 60)
