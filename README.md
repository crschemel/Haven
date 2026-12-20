# Haven: PPE Safety Detection

Haven spots missing safety gear on construction sites. It's a computer-vision model that detects five kinds of personal protective equipment (PPE), plus a desktop app that turns detections into violations, alerts and reports across multiple job sites.

I built the whole pipeline: merging seven public datasets into one 52k-image training set, training on rented and home GPUs, and building the Electron management app.

<p align="center">
  <img src="docs/images/sample_predictions.jpg" alt="Haven detections on validation images" width="800">
</p>

## Results

The current model is a YOLOv8n trained on 52,487 images. It runs fast enough for small edge devices.

| Metric | v1 | **v5 (current)** |
|---|---|---|
| mAP@50 | 0.571 | **0.684** |
| mAP@50-95 | 0.333 | **0.422** |
| Precision | 0.501 | **0.715** |
| Training images | ~16k | **52k** |

v1 to v3 kept training the same YOLOv8n model longer, each run picking up from the last one's weights (up to 160 more epochs), and stalled around 0.55 mAP@50. The jump in v5 came from the data: a larger, deduplicated dataset with consistent labels, not more epochs.

### Per class (v5, validation set of 5,245 images)

| Class | Precision | Recall | mAP@50 | mAP@50-95 |
|---|---|---|---|---|
| Hardhat | 0.812 | 0.921 | 0.887 | 0.542 |
| Goggles | 0.703 | 0.768 | 0.813 | 0.483 |
| Safety Vest | 0.677 | 0.613 | 0.703 | 0.521 |
| Gloves | 0.770 | 0.380 | 0.536 | 0.292 |
| Boots | 0.616 | 0.440 | 0.478 | 0.271 |

Hardhats and goggles are reliable. Gloves and boots are the weak spots: they're small, often partly hidden, and underrepresented in public data (boots have only 712 labeled instances in validation). The next step is more labeled examples of these two classes.

<p align="center">
  <img src="docs/images/training_curves.png" alt="Training and validation curves" width="800">
</p>

<details>
<summary>Confusion matrix and precision-recall curve</summary>
<p align="center">
  <img src="docs/images/confusion_matrix.png" alt="Normalized confusion matrix" width="600">
  <img src="docs/images/pr_curve.png" alt="Precision-recall curve" width="600">
</p>
</details>

## How it works

```
Camera frame ─► person detector ─► Haven PPE model ─► violation check ─► Haven Desktop
                (YOLOv8n, COCO)      (5 classes)       (missing gear?)     dashboard + alerts
```

1. **Data pipeline:** download seven public PPE datasets, remap each one's classes onto Haven's five, deduplicate, and split.
2. **Training:** two phases on a single GPU, with crash protection for long runs on rented cloud machines.
3. **Haven Desktop:** an Electron app that manages sites and cameras, logs violations, and sends alerts.

The camera-node software (ONNX inference on a Raspberry Pi 5 with a person detector plus the PPE model) is a work in progress and not in this repo yet.

### Data pipeline

`scripts/merge_datasets_v5.py` merges seven sources from Roboflow, Kaggle and Hugging Face. Each source labels PPE differently (SH17 alone has 17 classes, with "helmet", "glasses" and "shoes" where Haven wants Hardhat, Goggles and Boots), so each has its own mapping onto Haven's classes:

```
0: Hardhat   1: Safety Vest   2: Gloves   3: Goggles   4: Boots
```

Images that appear in more than one source are dropped by MD5 hash, so no image leaks between the train and validation sets. The result is an 80/10/10 split: 41,989 train, 5,248 val and 5,250 test images.

There's also `scripts/auto_label.py`, which pre-labels new images for review using a vision AI model. It works with Claude, OpenAI, Gemini, OpenRouter, local models through Ollama, or any OpenAI-compatible server (`--provider`). Every provider gets the same prompt and the same output checks.

### Training

- **Phase 1:** `train_v5.py` fine-tunes a COCO-pretrained YOLOv8n for 75 epochs at 640 px, with cosine LR, mixup and copy-paste augmentation.
- **Phase 2:** `refine_v5.py` freezes the first 10 backbone layers and trains 15 more epochs at 768 px. This helps small objects like goggles and gloves without relearning the backbone.
- **Crash protection:** `run_training_safe.sh` wraps any training script with preflight checks, a GPU watchdog (`gpu_watchdog.py` stops training cleanly on overheating or power spikes, on NVIDIA or AMD), logging, and up to three automatic resumes from the last checkpoint.

I trained on a home server with an AMD GPU (ROCm) and on rented NVIDIA GPUs on Vast.ai and RunPod. The setup scripts for both are in `scripts/`.

### Haven Desktop

An Electron + React + Tailwind app (`haven-desktop/`) for site managers:

- **Multiple sites and cameras.** It polls each camera node over the LAN for health, violations and stats.
- **Violation log** with a per-camera detail view.
- **Alerts** by email, SMS, webhook or file, with rules for each site.
- **Users and roles.** Local login, with admin-only settings.
- **REST API** on port 19877, with SHA-256-hashed API keys, so other tools can read sites, cameras and violations.
- **SQLite storage** (sql.js) with schema migrations.

## Quick start

```bash
git clone https://github.com/crschemel/Haven.git
cd Haven
pip install -r requirements.txt
```

Run the trained model on your own images:

```bash
python scripts/predict_image.py path/to/image.jpg --weights weights/best.pt   # writes an annotated copy
yolo predict model=weights/best.pt source=your_video.mp4  # or any Ultralytics source, e.g. 0 for a webcam
```

Run the desktop app:

```bash
cd haven-desktop
npm install
npm run dev
```

### Rebuild the dataset and retrain

```bash
cp .env.example .env                         # add Roboflow, Kaggle and Hugging Face keys
python scripts/download_datasets.py
python scripts/merge_datasets_v5.py
bash scripts/run_training_safe.sh --script train_v5.py
bash scripts/run_training_safe.sh --script refine_v5.py
```

## Project structure

```
Haven/
├── weights/best.pt          # current v5 model (6 MB)
├── data.yaml                # class definitions
├── training/                # v5 hyperparameters and per-epoch metrics
├── scripts/
│   ├── download_datasets.py # fetch the source datasets
│   ├── merge_datasets_v5.py # remap, deduplicate and split
│   ├── train_v5.py          # phase 1 training
│   ├── refine_v5.py         # phase 2 refinement
│   ├── run_training_safe.sh # watchdog and auto-resume wrapper
│   ├── gpu_watchdog.py
│   ├── auto_label.py        # AI pre-labeling (Claude, OpenAI, Gemini, local)
│   ├── predict_image.py
│   └── ...                  # analysis, calibration, cloud setup
├── haven-desktop/           # Electron + React management app
│   └── src/
│       ├── main/            # database, camera manager, API server, alerts, auth
│       └── renderer/        # React UI
└── docs/images/             # figures used in this README
```

## Built with

Python · PyTorch · Ultralytics YOLO · ONNX · Electron · React · Tailwind CSS · SQLite · ROCm and CUDA

## License

MIT. See [LICENSE](LICENSE).
