"""
Shield PPE Detection Demo
--------------------------
Upload an image, get back bounding boxes over detected PPE.

Usage:
    pip install flask          # one-time if not already installed
    python demo/server.py

Browser opens automatically at http://localhost:5050
"""

import base64
import io
import threading
import time
import webbrowser
from pathlib import Path

from flask import Flask, jsonify, render_template_string, request
from PIL import Image, ImageDraw, ImageFont
from ultralytics import YOLO

# ---------------------------------------------------------------------------
# Config — class names and colors match haven-rpi-deployment/inference/utils.py
# ---------------------------------------------------------------------------

CLASS_NAMES = ["Hardhat", "Safety Vest", "Gloves", "Goggles", "Boots"]

CLASS_COLORS_RGB = {
    0: (  0, 255,   0),  # Hardhat      green
    1: (255, 165,   0),  # Safety Vest  orange
    2: (255,   0, 255),  # Gloves       magenta
    3: (  0, 255, 255),  # Goggles      cyan
    4: (255, 255,   0),  # Boots        yellow
}

CLASS_COLORS_HEX = {
    0: "#00ff00",
    1: "#ffa500",
    2: "#ff00ff",
    3: "#00ffff",
    4: "#ffff00",
}

WEIGHTS_PATH = Path(__file__).parent.parent / "weights" / "best.pt"
CONF_THRESHOLD = 0.35
MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB

# ---------------------------------------------------------------------------
# Model (loaded once at startup)
# ---------------------------------------------------------------------------

model: YOLO = None  # type: ignore


def load_model():
    global model
    if not WEIGHTS_PATH.exists():
        raise FileNotFoundError(
            f"Weights not found at {WEIGHTS_PATH}\n"
            "Run from the Project_Haven root, or edit WEIGHTS_PATH in demo/server.py."
        )
    print(f"[Shield Demo] Loading model from {WEIGHTS_PATH} ...")
    model = YOLO(str(WEIGHTS_PATH))
    print("[Shield Demo] Warming up...")
    model.predict(Image.new("RGB", (640, 640)), verbose=False)
    print("[Shield Demo] Model ready.")


# ---------------------------------------------------------------------------
# Inference + drawing
# ---------------------------------------------------------------------------

def run_inference(pil_img: Image.Image):
    """Run YOLO inference and return (annotated_pil_image, detections, ms)."""
    t0 = time.perf_counter()
    results = model.predict(pil_img, conf=CONF_THRESHOLD, iou=0.45, verbose=False)
    ms = int((time.perf_counter() - t0) * 1000)

    result = results[0]
    annotated = pil_img.copy().convert("RGB")
    draw = ImageDraw.Draw(annotated)

    try:
        font = ImageFont.truetype("arial.ttf", 16)
        font_small = ImageFont.truetype("arial.ttf", 14)
    except (IOError, OSError):
        font = ImageFont.load_default()
        font_small = font

    detections = []

    if result.boxes is not None and len(result.boxes):
        boxes_xyxy = result.boxes.xyxy.cpu().numpy()
        confs      = result.boxes.conf.cpu().numpy()
        cls_ids    = result.boxes.cls.cpu().numpy().astype(int)

        # Sort by confidence descending for sidebar display
        order = confs.argsort()[::-1]

        for idx in order:
            x1, y1, x2, y2 = boxes_xyxy[idx]
            conf   = float(confs[idx])
            cls_id = int(cls_ids[idx])

            color_rgb = CLASS_COLORS_RGB.get(cls_id, (200, 200, 200))
            color_hex = CLASS_COLORS_HEX.get(cls_id, "#cccccc")
            name      = CLASS_NAMES[cls_id] if cls_id < len(CLASS_NAMES) else str(cls_id)
            label     = f"{name}  {conf:.0%}"

            # Bounding box
            draw.rectangle([x1, y1, x2, y2], outline=color_rgb, width=3)

            # Label background
            bbox_text = draw.textbbox((x1, y1 - 22), label, font=font)
            pad = 3
            draw.rectangle(
                [bbox_text[0] - pad, bbox_text[1] - pad,
                 bbox_text[2] + pad, bbox_text[3] + pad],
                fill=color_rgb,
            )
            draw.text((x1, y1 - 22), label, fill=(0, 0, 0), font=font)

            detections.append({
                "class":      name,
                "confidence": round(conf, 3),
                "color":      color_hex,
            })

    return annotated, detections, ms


def pil_to_b64(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()


# ---------------------------------------------------------------------------
# Flask app
# ---------------------------------------------------------------------------

app = Flask(__name__)

HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Shield — PPE Detection Demo</title>
<style>
  *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

  :root {
    --bg:             #0d1117;
    --surface:        #161b22;
    --surface-raised: #21262d;
    --border:         #30363d;
    --text:           #e6edf3;
    --muted:          #6b7280;
    --accent:         #f97316;
    --danger:         #ef4444;
    --success:        #22c55e;
  }

  body {
    background: var(--bg);
    color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    min-height: 100vh;
    display: flex;
    flex-direction: column;
  }

  /* ── Header ── */
  header {
    background: var(--surface);
    border-bottom: 1px solid var(--border);
    padding: 0 2rem;
    height: 56px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-shrink: 0;
  }
  .logo {
    display: flex;
    align-items: center;
    gap: 10px;
    font-weight: 700;
    font-size: 1.1rem;
    letter-spacing: 0.05em;
    color: var(--accent);
  }
  .logo svg { width: 22px; height: 22px; fill: var(--accent); }
  .header-right { color: var(--muted); font-size: 0.85rem; }
  .header-right span { color: var(--accent); font-weight: 600; }

  /* ── Main layout ── */
  main {
    flex: 1;
    display: flex;
    gap: 1.5rem;
    padding: 1.5rem 2rem;
    max-width: 1280px;
    width: 100%;
    margin: 0 auto;
  }

  /* ── Left panel ── */
  .panel-left {
    flex: 1;
    display: flex;
    flex-direction: column;
    gap: 1rem;
    min-width: 0;
  }

  /* ── Drop zone ── */
  #drop-zone {
    flex: 1;
    min-height: 480px;
    border: 2px dashed var(--border);
    border-radius: 12px;
    background: var(--surface);
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 1rem;
    cursor: pointer;
    transition: border-color 0.15s, background 0.15s;
    position: relative;
    overflow: hidden;
  }
  #drop-zone.drag-over {
    border-color: var(--accent);
    background: #1a1208;
  }
  #drop-zone.has-result { cursor: default; }
  .drop-icon { color: var(--muted); }
  .drop-text { color: var(--muted); font-size: 0.95rem; text-align: center; line-height: 1.6; }
  .drop-text strong { color: var(--text); display: block; font-size: 1.05rem; margin-bottom: 4px; }

  /* Result image */
  #result-img {
    display: none;
    width: 100%;
    height: 100%;
    object-fit: contain;
    border-radius: 10px;
  }

  /* Loading overlay */
  #loading-overlay {
    display: none;
    position: absolute;
    inset: 0;
    background: rgba(13,17,23,0.75);
    border-radius: 10px;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 1rem;
  }
  #loading-overlay.active { display: flex; }
  .spinner {
    width: 40px; height: 40px;
    border: 3px solid var(--border);
    border-top-color: var(--accent);
    border-radius: 50%;
    animation: spin 0.8s linear infinite;
  }
  @keyframes spin { to { transform: rotate(360deg); } }
  .loading-text { color: var(--muted); font-size: 0.9rem; }

  /* Action row */
  .action-row { display: flex; gap: 0.75rem; align-items: center; }
  #upload-btn {
    background: var(--accent);
    color: #fff;
    border: none;
    border-radius: 8px;
    padding: 0.55rem 1.2rem;
    font-size: 0.9rem;
    font-weight: 600;
    cursor: pointer;
    transition: opacity 0.15s;
  }
  #upload-btn:hover:not(:disabled) { opacity: 0.85; }
  #upload-btn:disabled { opacity: 0.4; cursor: not-allowed; }
  #reset-btn {
    display: none;
    background: var(--surface-raised);
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 0.55rem 1.2rem;
    font-size: 0.9rem;
    cursor: pointer;
    transition: background 0.15s;
  }
  #reset-btn:hover { background: var(--border); }
  #file-input { display: none; }

  /* Error banner */
  #error-banner {
    display: none;
    background: #2d0f0f;
    border: 1px solid var(--danger);
    color: #fca5a5;
    border-radius: 8px;
    padding: 0.75rem 1rem;
    font-size: 0.9rem;
  }
  #error-banner.active { display: block; }

  /* ── Right panel — detections sidebar ── */
  .panel-right {
    width: 280px;
    flex-shrink: 0;
    display: flex;
    flex-direction: column;
    gap: 1rem;
  }
  .sidebar-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 1.25rem;
    display: flex;
    flex-direction: column;
    gap: 1rem;
    flex: 1;
  }
  .sidebar-title {
    font-size: 0.75rem;
    font-weight: 700;
    letter-spacing: 0.1em;
    color: var(--muted);
    text-transform: uppercase;
    border-bottom: 1px solid var(--border);
    padding-bottom: 0.75rem;
  }
  .detection-list {
    display: flex;
    flex-direction: column;
    gap: 0.6rem;
    flex: 1;
  }
  .detection-item {
    display: flex;
    align-items: center;
    gap: 0.65rem;
  }
  .det-dot {
    width: 10px; height: 10px;
    border-radius: 50%;
    flex-shrink: 0;
  }
  .det-name {
    flex: 1;
    font-size: 0.9rem;
    color: var(--text);
  }
  .det-bar-wrap {
    width: 60px;
    height: 4px;
    background: var(--surface-raised);
    border-radius: 2px;
    overflow: hidden;
  }
  .det-bar { height: 100%; border-radius: 2px; }
  .det-pct {
    font-size: 0.8rem;
    color: var(--muted);
    width: 34px;
    text-align: right;
    font-variant-numeric: tabular-nums;
  }

  /* Empty / no-detection states */
  .sidebar-empty {
    flex: 1;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 0.5rem;
    color: var(--muted);
    font-size: 0.9rem;
    text-align: center;
  }
  .sidebar-empty svg { width: 32px; height: 32px; opacity: 0.4; }

  /* Footer stats */
  .sidebar-footer {
    border-top: 1px solid var(--border);
    padding-top: 0.75rem;
    display: flex;
    flex-direction: column;
    gap: 0.25rem;
  }
  .stat-row {
    display: flex;
    justify-content: space-between;
    font-size: 0.82rem;
    color: var(--muted);
  }
  .stat-row span:last-child { color: var(--text); font-weight: 500; }
</style>
</head>
<body>

<header>
  <div class="logo">
    <svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
      <path d="M12 1L3 5v6c0 5.55 3.84 10.74 9 12 5.16-1.26 9-6.45 9-12V5l-9-4z"/>
    </svg>
    SHIELD
  </div>
  <div class="header-right">PPE Detection Demo &nbsp;·&nbsp; <span>DeltaQ</span></div>
</header>

<main>
  <!-- Left: image panel -->
  <div class="panel-left">
    <div id="drop-zone"
         ondragover="onDragOver(event)"
         ondragleave="onDragLeave(event)"
         ondrop="onDrop(event)"
         onclick="onZoneClick(event)">

      <!-- Empty state -->
      <div id="empty-state">
        <svg class="drop-icon" width="48" height="48" viewBox="0 0 24 24" fill="none"
             stroke="currentColor" stroke-width="1.5">
          <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
          <polyline points="17 8 12 3 7 8"/>
          <line x1="12" y1="3" x2="12" y2="15"/>
        </svg>
        <div class="drop-text">
          <strong>Drop an image here</strong>
          or click to browse
        </div>
      </div>

      <!-- Result image -->
      <img id="result-img" alt="Detection result">

      <!-- Loading overlay -->
      <div id="loading-overlay">
        <div class="spinner"></div>
        <div class="loading-text">Running inference…</div>
      </div>
    </div>

    <!-- Error banner -->
    <div id="error-banner"></div>

    <!-- Action row -->
    <div class="action-row">
      <button id="upload-btn" onclick="triggerUpload()">Upload Image</button>
      <button id="reset-btn"  onclick="resetState()">Upload Another</button>
      <input  id="file-input" type="file" accept="image/*" onchange="onFileSelected(event)">
    </div>
  </div>

  <!-- Right: detections sidebar -->
  <div class="panel-right">
    <div class="sidebar-card">
      <div class="sidebar-title">Detections</div>

      <div class="detection-list" id="detection-list">
        <!-- Initial empty state -->
        <div class="sidebar-empty" id="sidebar-placeholder">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
            <circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>
          </svg>
          Upload an image to see detections
        </div>
      </div>

      <div class="sidebar-footer" id="sidebar-footer" style="display:none">
        <div class="stat-row">
          <span>Items detected</span>
          <span id="stat-count">—</span>
        </div>
        <div class="stat-row">
          <span>Inference time</span>
          <span id="stat-ms">—</span>
        </div>
      </div>
    </div>
  </div>
</main>

<script>
  // ── State ──────────────────────────────────────────────────────────────────
  let isLoading = false;
  let hasResult = false;

  // ── Drag-and-drop ──────────────────────────────────────────────────────────
  function onDragOver(e) {
    e.preventDefault();
    if (!hasResult) document.getElementById('drop-zone').classList.add('drag-over');
  }
  function onDragLeave(e) {
    document.getElementById('drop-zone').classList.remove('drag-over');
  }
  function onDrop(e) {
    e.preventDefault();
    document.getElementById('drop-zone').classList.remove('drag-over');
    if (hasResult || isLoading) return;
    const file = e.dataTransfer.files[0];
    if (file) processFile(file);
  }

  // ── Click to upload ────────────────────────────────────────────────────────
  function onZoneClick(e) {
    if (hasResult || isLoading) return;
    document.getElementById('file-input').click();
  }
  function triggerUpload() {
    document.getElementById('file-input').click();
  }
  function onFileSelected(e) {
    const file = e.target.files[0];
    if (file) processFile(file);
    e.target.value = '';
  }

  // ── Core: send to backend ──────────────────────────────────────────────────
  async function processFile(file) {
    if (isLoading) return;
    setLoading(true);
    hideError();

    const fd = new FormData();
    fd.append('image', file);

    try {
      const resp = await fetch('/detect', { method: 'POST', body: fd });
      const data = await resp.json();
      if (!resp.ok || data.error) throw new Error(data.error || 'Server error');
      showResult(data);
    } catch (err) {
      showError(err.message || 'Unknown error');
    } finally {
      setLoading(false);
    }
  }

  // ── UI updates ─────────────────────────────────────────────────────────────
  function setLoading(on) {
    isLoading = on;
    document.getElementById('loading-overlay').classList.toggle('active', on);
    document.getElementById('upload-btn').disabled = on;
  }

  function showResult(data) {
    hasResult = true;
    const zone = document.getElementById('drop-zone');
    const img  = document.getElementById('result-img');

    document.getElementById('empty-state').style.display = 'none';
    img.src = 'data:image/png;base64,' + data.image_b64;
    img.style.display = 'block';
    zone.classList.add('has-result');

    document.getElementById('upload-btn').style.display = 'none';
    document.getElementById('reset-btn').style.display  = 'inline-block';

    renderSidebar(data.detections, data.inference_ms);
  }

  function resetState() {
    hasResult = false;
    const zone = document.getElementById('drop-zone');
    const img  = document.getElementById('result-img');

    img.style.display = 'none';
    img.src = '';
    document.getElementById('empty-state').style.display = '';
    zone.classList.remove('has-result', 'drag-over');

    document.getElementById('upload-btn').style.display = 'inline-block';
    document.getElementById('reset-btn').style.display  = 'none';

    renderSidebar(null, null);
    hideError();
  }

  function renderSidebar(detections, ms) {
    const list    = document.getElementById('detection-list');
    const footer  = document.getElementById('sidebar-footer');
    const statCnt = document.getElementById('stat-count');
    const statMs  = document.getElementById('stat-ms');

    if (!detections) {
      list.innerHTML = `
        <div class="sidebar-empty" id="sidebar-placeholder">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
            <circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>
          </svg>
          Upload an image to see detections
        </div>`;
      footer.style.display = 'none';
      return;
    }

    if (detections.length === 0) {
      list.innerHTML = `
        <div class="sidebar-empty">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
            <circle cx="12" cy="12" r="10"/>
            <line x1="8" y1="12" x2="16" y2="12"/>
          </svg>
          No PPE detected
        </div>`;
    } else {
      list.innerHTML = detections.map(d => `
        <div class="detection-item">
          <div class="det-dot" style="background:${d.color}"></div>
          <div class="det-name">${d.class}</div>
          <div class="det-bar-wrap">
            <div class="det-bar" style="width:${Math.round(d.confidence*100)}%;background:${d.color}"></div>
          </div>
          <div class="det-pct">${Math.round(d.confidence*100)}%</div>
        </div>`).join('');
    }

    statCnt.textContent = detections.length === 1 ? '1 item' : `${detections.length} items`;
    statMs.textContent  = `${ms} ms`;
    footer.style.display = 'flex';
  }

  function showError(msg) {
    const el = document.getElementById('error-banner');
    el.textContent = 'Error: ' + msg;
    el.classList.add('active');
  }
  function hideError() {
    document.getElementById('error-banner').classList.remove('active');
  }
</script>
</body>
</html>"""


@app.route("/")
def index():
    return render_template_string(HTML)


@app.route("/detect", methods=["POST"])
def detect():
    if "image" not in request.files:
        return jsonify({"error": "No image file provided"}), 400

    file = request.files["image"]
    data = file.read()

    if len(data) > MAX_IMAGE_BYTES:
        return jsonify({"error": f"Image too large (max {MAX_IMAGE_BYTES // 1024 // 1024} MB)"}), 400

    try:
        pil_img = Image.open(io.BytesIO(data)).convert("RGB")
    except Exception:
        return jsonify({"error": "Could not open image — unsupported format"}), 400

    try:
        annotated, detections, ms = run_inference(pil_img)
    except Exception as e:
        return jsonify({"error": f"Inference failed: {e}"}), 500

    return jsonify({
        "image_b64":   pil_to_b64(annotated),
        "detections":  detections,
        "inference_ms": ms,
    })


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    load_model()

    port = 5050
    url  = f"http://localhost:{port}"
    print(f"[Shield Demo] Starting server at {url}")
    threading.Timer(1.2, lambda: webbrowser.open(url)).start()

    app.run(host="127.0.0.1", port=port, debug=False)
