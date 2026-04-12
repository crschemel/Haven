# Haven — PPE Safety Detection

A real-time PPE (Personal Protective Equipment) detection system built to keep construction workers safe. Haven uses computer vision to spot missing safety gear on job sites and is designed to run on edge devices like a Raspberry Pi with a camera module.

<p align="center">
  <img src="training/visualizations/val_batch0_pred.jpg" alt="Haven model predictions on validation images" width="720">
</p>

---

## What It Does

Haven detects five classes of protective equipment in images and video:

| Class | What It Detects |
|-------|-----------------|
| Hardhat | Head protection (hard hats, helmets) |
| Safety Vest | High-visibility vests |
| Gloves | Hand protection |
| Goggles | Eye protection (safety glasses, goggles) |
| Boots | Protective footwear |

The end goal is a two-model violation detection pipeline: a pretrained YOLO model finds people in the frame, Haven checks each person for required PPE, and missing gear triggers an alert to the site manager.

## Model

Haven is built on [YOLO26n](https://docs.ultralytics.com/) (nano) — a lightweight object detection architecture chosen specifically for edge deployment.

| Parameter | Value |
|-----------|-------|
| Architecture | YOLO26n (Ultralytics) |
| Input Size | 640 x 640 |
| Batch Size | 16 |
| Epochs | 50 |
| Optimizer | SGD (auto) |
| Checkpoint Size | 5.2 MB |

## Training Results

The model was trained for 50 epochs on a curated dataset of ~16,000 images sourced from Roboflow, Kaggle, and HuggingFace. All loss curves were still trending downward at epoch 50, meaning the model has room to improve with additional training.

| Metric | Score |
|--------|-------|
| mAP@50 | 0.540 |
| mAP@50-95 | 0.317 |
| Precision | 0.494 |
| Recall | 0.685 |

<p align="center">
  <img src="training/visualizations/results.png" alt="Training curves over 50 epochs" width="800">
</p>

## Quick Start

### 1. Clone and install

```bash
git clone https://github.com/your-username/Project_Haven.git
cd Project_Haven
pip install -r requirements.txt
```

### 2. Run inference

```bash
# On a single image
yolo predict model=weights/best.pt source=your_image.jpg

# On a video
yolo predict model=weights/best.pt source=your_video.mp4

# On a webcam
yolo predict model=weights/best.pt source=0
```

### 3. Validate the model

```bash
yolo val model=weights/best.pt data=data.yaml
```

### 4. Resume training

```bash
yolo train model=weights/best.pt data=data.yaml epochs=100 imgsz=640 batch=16 device=0 patience=25
```

## Dataset

The training data was assembled from multiple open-source PPE detection datasets:

| Source | Dataset | Images |
|--------|---------|--------|
| Roboflow | Hard Hats (20k) | ~20,000 |
| Roboflow | Safety Vests | ~3,900 |
| Roboflow | PPE Monitoring (11 classes) | ~9,900 |
| Kaggle | SH17 PPE Detection | ~8,100 |
| Kaggle | PPE YOLOv8 | ~2,800 |
| HuggingFace | Protective Equipment | ~12,000 |

To download the raw datasets yourself:

```bash
cp .env.example .env
# Fill in your API keys in .env
python scripts/download_datasets.py
```

## Project Structure

```
Project_Haven/
├── README.md
├── LICENSE
├── requirements.txt
├── .env.example           # Template for API credentials
├── data.yaml              # Dataset class definitions
├── scripts/
│   └── download_datasets.py   # Bulk dataset downloader
├── training/
│   ├── args.yaml              # Training hyperparameters
│   ├── results.csv            # Per-epoch metrics
│   └── visualizations/
│       ├── results.png        # Loss and metric curves
│       └── val_batch0_pred.jpg
└── weights/
    └── best.pt                # Trained model checkpoint (5.2 MB)
```

## Roadmap

- [ ] Resume training for more epochs — losses are still decreasing
- [ ] Improve precision (currently 0.49) with better data curation
- [ ] Build violation detection pipeline (person detection + PPE detection)
- [ ] Deploy to Raspberry Pi with camera module
- [ ] Add real-time alerting system for site managers

## License

This project is licensed under the [MIT License](LICENSE).
