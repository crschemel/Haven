"""
Vision-LLM Auto-Labeling for Haven PPE Detection
=================================================
Sends unlabeled images to a vision-capable AI model, asks it to find PPE
items, and writes YOLO-format .txt annotation files.

Works with several providers:

    --provider    Needs                 Notes
    anthropic     ANTHROPIC_API_KEY     Claude (default). Default model: claude-sonnet-5-5
    openai        OPENAI_API_KEY        OpenAI's API. Pass --model
    gemini        GEMINI_API_KEY        Google Gemini through its OpenAI-compatible endpoint. Pass --model
    openrouter    OPENROUTER_API_KEY    Any vision model on OpenRouter. Pass --model
    ollama        (nothing)             Local models, e.g. --model qwen2.5vl or llava. Free
    custom        --base-url            Any other OpenAI-compatible server (LM Studio, vLLM, ...)

Every provider gets the same prompt and the same output checks, so labels
from different models are comparable.

Haven classes:  0=Hardhat, 1=Safety Vest, 2=Gloves, 3=Goggles, 4=Boots

Usage:
    # Label all images in a directory with Claude
    python scripts/auto_label.py --input datasets/frames/

    # Use a different provider
    python scripts/auto_label.py --input datasets/frames/ --provider openai --model <model-id>
    python scripts/auto_label.py --input datasets/frames/ --provider ollama --model qwen2.5vl
    python scripts/auto_label.py --input datasets/frames/ --provider custom \\
        --base-url http://localhost:1234/v1 --model <model-id>

    # With verification visualization
    python scripts/auto_label.py --input datasets/frames/ --verify

    # Dry run with cost estimate only
    python scripts/auto_label.py --input datasets/frames/ --dry-run

    # Set prices for a model the script doesn't know (USD per million tokens)
    python scripts/auto_label.py --input datasets/frames/ --provider openai --model <id> \\
        --price-in 2.50 --price-out 10.00

Install:
    pip install -r requirements_data.txt   # includes anthropic and openai
"""

import argparse
import base64
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

try:
    from tqdm import tqdm
except ImportError:
    def tqdm(iterable, **kwargs):
        return iterable

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

# ---------------------------------------------------------------------------
# Haven class definitions — used in the labeling prompt
# ---------------------------------------------------------------------------
HAVEN_CLASSES = {
    0: {
        "name": "Hardhat",
        "description": "A rigid protective helmet worn on the head. Typically white, yellow, orange, or blue. Has a brim and a rounded dome shape. Includes construction hard hats, safety helmets, and bump caps.",
        "color": (255, 0, 0),  # Red for visualization
    },
    1: {
        "name": "Safety Vest",
        "description": "A high-visibility vest or jacket worn over clothing. Usually bright yellow, orange, or lime green with reflective silver/grey stripes. Can be a full vest, a jacket, or a sleeveless tabard.",
        "color": (0, 255, 0),  # Green
    },
    2: {
        "name": "Gloves",
        "description": "Protective hand covering. Includes work gloves, rubber gloves, leather gloves, cut-resistant gloves. Look for distinct hand coverings that are not bare skin. Each glove counts as one detection — label left and right gloves separately if both visible.",
        "color": (0, 0, 255),  # Blue
    },
    3: {
        "name": "Goggles",
        "description": "Protective eyewear covering the eyes. Includes safety glasses, safety goggles, protective eyewear, and face shields worn over the eyes. Must be distinct from regular prescription glasses — look for wraparound frames, side shields, or industrial styling.",
        "color": (255, 255, 0),  # Yellow
    },
    4: {
        "name": "Boots",
        "description": "Protective footwear. Includes steel-toe boots, work boots, safety shoes, rubber boots. Look for sturdy, industrial-style footwear that covers the ankle. Each boot counts as one detection — label left and right boots separately if both visible.",
        "color": (255, 0, 255),  # Magenta
    },
}

# ---------------------------------------------------------------------------
# Labeling prompt engineering
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """\
You are an expert PPE (Personal Protective Equipment) detection annotator for construction \
and industrial safety images. Your task is to identify and locate PPE items in images with \
precise bounding boxes in YOLO format.

You must be CONSERVATIVE — only label items you are confident about. If unsure, skip it. \
False positives are worse than missed detections for training data quality."""

USER_PROMPT_TEMPLATE = """\
Analyze this image and detect all Personal Protective Equipment (PPE) items visible.

## PPE Classes to Detect

| Class ID | Name | Visual Description |
|----------|------|-------------------|
| 0 | Hardhat | {cls_0_desc} |
| 1 | Safety Vest | {cls_1_desc} |
| 2 | Gloves | {cls_2_desc} |
| 3 | Goggles | {cls_3_desc} |
| 4 | Boots | {cls_4_desc} |

## Output Format

Return your annotations as a JSON object with this exact structure:
```json
{{
  "annotations": [
    {{
      "class_id": <0-4>,
      "class_name": "<name>",
      "confidence": "<high|medium>",
      "bbox": [<x_center>, <y_center>, <width>, <height>]
    }}
  ],
  "persons_detected": <number>,
  "notes": "<optional notes about the scene>"
}}
```

## Bounding Box Format (YOLO)
- All values are NORMALIZED to [0.0, 1.0] relative to image dimensions
- x_center: horizontal center of the bounding box (0=left edge, 1=right edge)
- y_center: vertical center of the bounding box (0=top edge, 1=bottom edge)
- width: width of the bounding box as fraction of image width
- height: height of the bounding box as fraction of image height
- The bounding box should tightly enclose the PPE item

## Rules
1. Only label items you are CONFIDENT about (high or medium confidence)
2. Skip items that are too small, occluded >50%, or ambiguous
3. Each visible glove and boot should be a separate annotation
4. Do NOT label regular clothing as safety vests — it must be high-visibility
5. Do NOT label regular glasses as goggles — they must be safety/protective eyewear
6. Do NOT label regular shoes as boots — they must be work/safety boots
7. If the image has no PPE items at all, return an empty annotations list

## Example
For an image showing a worker wearing a yellow hardhat and orange safety vest:
```json
{{
  "annotations": [
    {{"class_id": 0, "class_name": "Hardhat", "confidence": "high", "bbox": [0.45, 0.12, 0.15, 0.10]}},
    {{"class_id": 1, "class_name": "Safety Vest", "confidence": "high", "bbox": [0.44, 0.45, 0.30, 0.35]}}
  ],
  "persons_detected": 1,
  "notes": "Worker on construction site, clear view"
}}
```

Now analyze the provided image and return ONLY the JSON object, no other text."""


def build_prompt() -> str:
    return USER_PROMPT_TEMPLATE.format(
        cls_0_desc=HAVEN_CLASSES[0]["description"],
        cls_1_desc=HAVEN_CLASSES[1]["description"],
        cls_2_desc=HAVEN_CLASSES[2]["description"],
        cls_3_desc=HAVEN_CLASSES[3]["description"],
        cls_4_desc=HAVEN_CLASSES[4]["description"],
    )


# ---------------------------------------------------------------------------
# Image encoding
# ---------------------------------------------------------------------------

def encode_image_base64(image_path: Path, max_size: int = 1568) -> tuple:
    """Resize and encode image to base64 for Claude API. Returns (base64_str, media_type)."""
    img = Image.open(image_path).convert("RGB")

    # Resize if too large (Claude vision works best <= 1568px on longest side)
    w, h = img.size
    if max(w, h) > max_size:
        scale = max_size / max(w, h)
        img = img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)

    # Determine format
    suffix = image_path.suffix.lower()
    if suffix in (".png",):
        fmt, media = "PNG", "image/png"
    elif suffix in (".webp",):
        fmt, media = "WEBP", "image/webp"
    else:
        fmt, media = "JPEG", "image/jpeg"

    import io
    buf = io.BytesIO()
    img.save(buf, format=fmt, quality=90)
    b64 = base64.standard_b64encode(buf.getvalue()).decode("utf-8")

    return b64, media


# ---------------------------------------------------------------------------
# Providers
# ---------------------------------------------------------------------------
# Each provider turns (system prompt, user prompt, image) into
# (response text, input tokens, output tokens). Everything else (prompt,
# JSON parsing, validation, YOLO output) is shared.

# base_url None means the SDK's own default. price is USD per million tokens
# (input, output); None means unknown, so only token counts are reported.
PROVIDERS = {
    "anthropic": {
        "sdk": "anthropic",
        "key_env": "ANTHROPIC_API_KEY",
        "base_url": None,
        "default_model": "claude-sonnet-5-5",
        "prices": {"claude-sonnet-5-5": (2.00, 10.00), "claude-opus-5-5": (4.00, 20.00)},
    },
    "openai": {
        "sdk": "openai",
        "key_env": "OPENAI_API_KEY",
        "base_url": None,
        "default_model": None,
        "prices": {},
    },
    "gemini": {
        "sdk": "openai",
        "key_env": "GEMINI_API_KEY",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "default_model": None,
        "prices": {},
    },
    "openrouter": {
        "sdk": "openai",
        "key_env": "OPENROUTER_API_KEY",
        "base_url": "https://openrouter.ai/api/v1",
        "default_model": None,
        "prices": {},
    },
    "ollama": {
        "sdk": "openai",
        "key_env": None,  # local, no key
        "base_url": "http://localhost:11434/v1",
        "default_model": None,
        "free": True,
    },
    "custom": {
        "sdk": "openai",
        "key_env": None,  # set with --api-key-env if the server needs one
        "base_url": None,  # required: --base-url
        "default_model": None,
        "prices": {},
    },
}


class VisionLabeler:
    """Base class: one vision-model call per image."""

    def __init__(self, model: str):
        self.model = model

    def complete(self, system: str, prompt: str, b64: str, media_type: str) -> tuple:
        """Return (response_text, input_tokens, output_tokens)."""
        raise NotImplementedError


class AnthropicLabeler(VisionLabeler):
    def __init__(self, model: str, api_key: str, base_url: str = None):
        super().__init__(model)
        import anthropic
        kwargs = {"api_key": api_key}
        if base_url:
            kwargs["base_url"] = base_url
        self.client = anthropic.Anthropic(**kwargs)

    def complete(self, system, prompt, b64, media_type):
        message = self.client.messages.create(
            model=self.model,
            max_tokens=2048,
            system=system,
            messages=[{
                "role": "user",
                "content": [
                    {"type": "image",
                     "source": {"type": "base64", "media_type": media_type, "data": b64}},
                    {"type": "text", "text": prompt},
                ],
            }],
        )
        # Newer Claude models can return thinking blocks before the answer,
        # so join the text blocks instead of assuming content[0] is text.
        text = "".join(b.text for b in message.content if getattr(b, "type", "") == "text")
        return text, message.usage.input_tokens, message.usage.output_tokens


class OpenAICompatibleLabeler(VisionLabeler):
    """OpenAI's Chat Completions format, which OpenAI, Gemini, OpenRouter,
    Ollama, LM Studio, vLLM and most other servers accept."""

    def __init__(self, model: str, api_key: str, base_url: str = None):
        super().__init__(model)
        import openai
        kwargs = {"api_key": api_key}
        if base_url:
            kwargs["base_url"] = base_url
        self.client = openai.OpenAI(**kwargs)

    def complete(self, system, prompt, b64, media_type):
        response = self.client.chat.completions.create(
            model=self.model,
            max_tokens=2048,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": [
                    {"type": "image_url",
                     "image_url": {"url": f"data:{media_type};base64,{b64}"}},
                    {"type": "text", "text": prompt},
                ]},
            ],
        )
        text = response.choices[0].message.content or ""
        usage = getattr(response, "usage", None)
        in_tok = getattr(usage, "prompt_tokens", 0) or 0
        out_tok = getattr(usage, "completion_tokens", 0) or 0
        return text, in_tok, out_tok


def make_labeler(provider: str, model: str = None, base_url: str = None,
                 api_key_env: str = None) -> VisionLabeler:
    """Build the labeler for a provider, checking keys and required options."""
    if provider not in PROVIDERS:
        raise SystemExit(f"[ERROR] Unknown provider '{provider}'. Choose from: {', '.join(PROVIDERS)}")
    cfg = PROVIDERS[provider]

    model = model or cfg["default_model"]
    if not model:
        raise SystemExit(f"[ERROR] --model is required for --provider {provider}")

    base_url = base_url or cfg["base_url"]
    if provider == "custom" and not base_url:
        raise SystemExit("[ERROR] --base-url is required for --provider custom")

    key_env = api_key_env or cfg["key_env"]
    if key_env:
        api_key = os.environ.get(key_env, "")
        if not api_key:
            raise SystemExit(f"[ERROR] {key_env} is not set (needed for --provider {provider})")
    else:
        # Local servers ignore the key, but the SDK insists on having one.
        api_key = "not-needed"

    cls = AnthropicLabeler if cfg["sdk"] == "anthropic" else OpenAICompatibleLabeler
    return cls(model, api_key, base_url)


def parse_model_json(response_text: str) -> dict:
    """Pull the JSON object out of a model reply. Models may wrap it in
    ```json fences, add a sentence before it, or return it bare."""
    fenced = re.search(r"```(?:json)?\s*(.*?)```", response_text, re.DOTALL)
    candidates = [fenced.group(1)] if fenced else []
    candidates.append(response_text.strip())
    braces = re.search(r"\{.*\}", response_text, re.DOTALL)
    if braces:
        candidates.append(braces.group(0))

    for c in candidates:
        try:
            result = json.loads(c)
            if isinstance(result, dict):
                return result
        except json.JSONDecodeError:
            continue
    return {"annotations": [], "error": "Failed to parse response"}


def label_image(labeler: VisionLabeler, image_path: Path) -> dict:
    """Send one image to the model for PPE detection. Returns parsed annotations."""
    b64, media_type = encode_image_base64(image_path)
    text, in_tok, out_tok = labeler.complete(SYSTEM_PROMPT, build_prompt(), b64, media_type)

    result = parse_model_json(text)
    result["_usage"] = {"input_tokens": in_tok, "output_tokens": out_tok}
    return result


def annotations_to_yolo(annotations: list) -> str:
    """Convert parsed annotations to YOLO format label text."""
    lines = []
    for ann in annotations:
        # Different models return numbers as strings or floats ("0", 0.0),
        # so coerce before validating.
        try:
            cls_id = int(ann.get("class_id"))
            bbox = [float(v) for v in ann.get("bbox", [])]
        except (TypeError, ValueError):
            continue

        if len(bbox) != 4:
            continue
        if cls_id < 0 or cls_id > 4:
            continue

        # Validate bbox values
        x_c, y_c, w, h = bbox
        if not all(0.0 <= v <= 1.0 for v in [x_c, y_c, w, h]):
            continue
        if w <= 0 or h <= 0:
            continue

        lines.append(f"{cls_id} {x_c:.6f} {y_c:.6f} {w:.6f} {h:.6f}")

    return "\n".join(lines) + ("\n" if lines else "")


# ---------------------------------------------------------------------------
# Verification / visualization
# ---------------------------------------------------------------------------

def draw_labels_on_image(image_path: Path, label_path: Path, output_path: Path):
    """Draw bounding boxes on an image for visual verification."""
    if not HAS_PIL:
        return

    img = Image.open(image_path).convert("RGB")
    draw = ImageDraw.Draw(img)
    w, h = img.size

    if not label_path.exists():
        img.save(output_path)
        return

    for line in label_path.read_text().strip().splitlines():
        parts = line.strip().split()
        if len(parts) < 5:
            continue

        cls_id = int(parts[0])
        x_c, y_c, bw, bh = [float(v) for v in parts[1:5]]

        # Convert YOLO to pixel coords
        x1 = int((x_c - bw / 2) * w)
        y1 = int((y_c - bh / 2) * h)
        x2 = int((x_c + bw / 2) * w)
        y2 = int((y_c + bh / 2) * h)

        color = HAVEN_CLASSES.get(cls_id, {}).get("color", (255, 255, 255))
        name = HAVEN_CLASSES.get(cls_id, {}).get("name", f"cls_{cls_id}")

        # Draw box
        draw.rectangle([x1, y1, x2, y2], outline=color, width=3)

        # Draw label
        try:
            font = ImageFont.truetype("arial.ttf", 16)
        except (IOError, OSError):
            font = ImageFont.load_default()

        text = f"{name}"
        text_bbox = draw.textbbox((x1, y1 - 20), text, font=font)
        draw.rectangle(text_bbox, fill=color)
        draw.text((x1, y1 - 20), text, fill=(0, 0, 0), font=font)

    img.save(output_path)


# ---------------------------------------------------------------------------
# Cost estimation
# ---------------------------------------------------------------------------

def resolve_prices(provider: str, model: str, price_in: float = None,
                   price_out: float = None):
    """Return (input, output) USD per million tokens, or None if unknown.
    --price-in/--price-out override the built-in table."""
    if price_in is not None and price_out is not None:
        return (price_in, price_out)
    cfg = PROVIDERS.get(provider, {})
    if cfg.get("free"):
        return (0.0, 0.0)
    return cfg.get("prices", {}).get(model)


def estimate_cost(total_input_tokens: int, total_output_tokens: int, prices) -> float:
    """Cost in USD, or None when prices are unknown."""
    if prices is None:
        return None
    return (total_input_tokens / 1_000_000) * prices[0] + (total_output_tokens / 1_000_000) * prices[1]


def format_cost(cost) -> str:
    return f"${cost:.2f}" if cost is not None else "unknown (pass --price-in and --price-out)"


# ---------------------------------------------------------------------------
# Main labeling pipeline
# ---------------------------------------------------------------------------

def label_directory(
    input_dir: Path,
    output_dir: Path = None,
    provider: str = "anthropic",
    model: str = None,
    base_url: str = None,
    api_key_env: str = None,
    price_in: float = None,
    price_out: float = None,
    batch_size: int = 50,
    delay: float = 0.5,
    skip_existing: bool = True,
    verify: bool = False,
    dry_run: bool = False,
):
    """Label all images in a directory using a vision model."""
    model = model or PROVIDERS.get(provider, {}).get("default_model")
    prices = resolve_prices(provider, model, price_in, price_out)

    # Find all images
    images = sorted([
        p for p in input_dir.rglob("*")
        if p.suffix.lower() in IMAGE_EXTENSIONS
        and not any(part.startswith(".") for part in p.parts)
    ])

    if not images:
        print(f"No images found in {input_dir}")
        return

    # Determine output directories
    if output_dir is None:
        # Write labels alongside images
        label_dir = input_dir
    else:
        label_dir = output_dir
        label_dir.mkdir(parents=True, exist_ok=True)

    verify_dir = input_dir.parent / "verify" if verify else None
    if verify_dir:
        verify_dir.mkdir(parents=True, exist_ok=True)

    # Filter out already-labeled images
    if skip_existing:
        unlabeled = []
        for img in images:
            lbl = (label_dir / img.relative_to(input_dir)).with_suffix(".txt") if output_dir else img.with_suffix(".txt")
            if not lbl.exists():
                unlabeled.append(img)
        print(f"Found {len(images)} images, {len(images) - len(unlabeled)} already labeled, {len(unlabeled)} to process")
        images = unlabeled
    else:
        print(f"Found {len(images)} images to label")

    if not images:
        print("All images already labeled!")
        return

    # ── Dry run: cost estimate ──
    if dry_run:
        # Estimate ~1500 input tokens per image (image + prompt), ~200 output tokens
        est_input = len(images) * 1600
        est_output = len(images) * 200
        est_cost = estimate_cost(est_input, est_output, prices)
        print(f"\n  DRY RUN — Cost Estimate ({provider}, {model or 'no model set'}):")
        print(f"    Images to label: {len(images)}")
        print(f"    Est. input tokens:  {est_input:,}")
        print(f"    Est. output tokens: {est_output:,}")
        print(f"    Est. total cost:    {format_cost(est_cost)}")
        print(f"\n  Note: Actual cost depends on image size and complexity.")
        print(f"  Vision images cost more tokens than text (~1000-2000 tokens per image).")
        return

    # ── Initialize the model client ──
    labeler = make_labeler(provider, model, base_url, api_key_env)

    # ── Label images ──
    total_input_tokens = 0
    total_output_tokens = 0
    total_annotations = 0
    errors = 0
    results_log = []

    print(f"\nLabeling {len(images)} images with {provider} / {model}...")
    print(f"  Delay between requests: {delay}s")
    print(f"  Verify mode: {'ON' if verify else 'OFF'}")
    print()

    for i, img_path in enumerate(tqdm(images, desc="Labeling")):
        try:
            result = label_image(labeler, img_path)

            annotations = result.get("annotations", [])
            usage = result.get("_usage", {})

            total_input_tokens += usage.get("input_tokens", 0)
            total_output_tokens += usage.get("output_tokens", 0)

            # Filter to only high/medium confidence
            filtered = [a for a in annotations if a.get("confidence") in ("high", "medium")]

            # Write YOLO label file
            if output_dir:
                rel = img_path.relative_to(input_dir)
                lbl_path = (label_dir / rel).with_suffix(".txt")
                lbl_path.parent.mkdir(parents=True, exist_ok=True)
            else:
                lbl_path = img_path.with_suffix(".txt")

            yolo_text = annotations_to_yolo(filtered)
            lbl_path.write_text(yolo_text)

            total_annotations += len(filtered)

            # Verification visualization
            if verify and verify_dir:
                verify_path = verify_dir / f"verify_{img_path.stem}.jpg"
                draw_labels_on_image(img_path, lbl_path, verify_path)

            results_log.append({
                "image": str(img_path.name),
                "annotations": len(filtered),
                "persons": result.get("persons_detected", 0),
                "notes": result.get("notes", ""),
            })

        except Exception as e:
            errors += 1
            print(f"\n  [ERROR] {img_path.name}: {e}")
            results_log.append({
                "image": str(img_path.name),
                "error": str(e),
            })

        # Rate limiting
        if delay > 0 and i < len(images) - 1:
            time.sleep(delay)

    # ── Summary ──
    cost = estimate_cost(total_input_tokens, total_output_tokens, prices)

    print("\n" + "=" * 60)
    print("AUTO-LABELING COMPLETE")
    print("=" * 60)
    print(f"  Images processed: {len(images)}")
    print(f"  Total annotations: {total_annotations}")
    print(f"  Errors: {errors}")
    print(f"  Input tokens:  {total_input_tokens:,}")
    print(f"  Output tokens: {total_output_tokens:,}")
    print(f"  Estimated cost: {format_cost(cost)}")

    if verify and verify_dir:
        print(f"\n  Verification images saved to: {verify_dir}")

    # Save labeling log
    log_path = (output_dir or input_dir) / "_labeling_log.json"
    log_data = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "provider": provider,
        "model": model,
        "images_processed": len(images),
        "total_annotations": total_annotations,
        "errors": errors,
        "total_input_tokens": total_input_tokens,
        "total_output_tokens": total_output_tokens,
        "estimated_cost_usd": round(cost, 4) if cost is not None else None,
        "results": results_log,
    }
    log_path.write_text(json.dumps(log_data, indent=2))
    print(f"  Log saved to: {log_path}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Auto-label images for PPE detection with a vision AI model "
                    "(Claude, OpenAI, Gemini, OpenRouter, Ollama or any OpenAI-compatible server)"
    )
    parser.add_argument("--input", type=str, required=True,
                        help="Directory of images to label")
    parser.add_argument("--output", type=str, default=None,
                        help="Output directory for labels (default: alongside images)")
    parser.add_argument("--provider", type=str, default="anthropic", choices=list(PROVIDERS),
                        help="Which AI provider to use (default: anthropic)")
    parser.add_argument("--model", type=str, default=None,
                        help="Model ID. Default for anthropic: claude-sonnet-5-5; required for the others")
    parser.add_argument("--base-url", type=str, default=None,
                        help="Override the API URL (required for --provider custom)")
    parser.add_argument("--api-key-env", type=str, default=None,
                        help="Name of the environment variable holding the API key, "
                             "if not the provider's usual one")
    parser.add_argument("--price-in", type=float, default=None,
                        help="USD per million input tokens, for the cost estimate")
    parser.add_argument("--price-out", type=float, default=None,
                        help="USD per million output tokens, for the cost estimate")
    parser.add_argument("--batch-size", type=int, default=50,
                        help="(Reserved for future batch API support)")
    parser.add_argument("--delay", type=float, default=0.5,
                        help="Delay between API calls in seconds (default: 0.5)")
    parser.add_argument("--skip-existing", action="store_true", default=True,
                        help="Skip images that already have label files (default: True)")
    parser.add_argument("--no-skip-existing", action="store_true",
                        help="Re-label all images even if labels exist")
    parser.add_argument("--verify", action="store_true",
                        help="Generate verification images with drawn bounding boxes")
    parser.add_argument("--dry-run", action="store_true",
                        help="Estimate cost without making API calls")
    args = parser.parse_args()

    input_dir = Path(args.input).resolve()
    output_dir = Path(args.output).resolve() if args.output else None

    if not input_dir.exists():
        print(f"[ERROR] Input directory not found: {input_dir}")
        sys.exit(1)

    skip_existing = not args.no_skip_existing

    label_directory(
        input_dir=input_dir,
        output_dir=output_dir,
        provider=args.provider,
        model=args.model,
        base_url=args.base_url,
        api_key_env=args.api_key_env,
        price_in=args.price_in,
        price_out=args.price_out,
        batch_size=args.batch_size,
        delay=args.delay,
        skip_existing=skip_existing,
        verify=args.verify,
        dry_run=args.dry_run,
    )


if __name__ == "__main__":
    main()
