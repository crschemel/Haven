# Haven PPE Monitor — Raspberry Pi Deployment

Detects missing PPE (hardhat, safety vest, gloves, goggles, boots) using two models:
1. **YOLOv8n** (COCO) — finds people in the frame  
2. **Haven YOLO26n** — finds PPE gear  

A violation is flagged when a person is found without any required PPE item.

## Hardware
- Raspberry Pi 5 (4GB or 8GB)
- Raspberry Pi Camera Module 3

## Quick Start

**On your main machine**, copy the deployment package to the Pi:
```bash
scp -r haven-rpi-deployment/ pi@<PI_IP>:/home/pi/haven-rpi-deployment
```

**On the Pi**, run the installer:
```bash
cd /home/pi/haven-rpi-deployment
bash install.sh
```

Edit the config:
```bash
nano /opt/haven-monitor/config/config.yaml
```

Start the service:
```bash
sudo systemctl start haven-monitor
sudo systemctl status haven-monitor
```

## Configuration

Key settings in `/opt/haven-monitor/config/config.yaml`:

| Setting | Default | Description |
|---------|---------|-------------|
| `inference_fps` | 10 | Frames per second to process |
| `confidence_threshold` | 0.45 | Min detection confidence |
| `containment_threshold` | 0.5 | How much of a PPE bbox must be inside a person bbox |
| `required_ppe_classes` | [0,1,2,3,4] | Which PPE is required (see below) |
| `alerts.cooldown_seconds` | 60 | Seconds between repeated alerts for same person |
| `alerts.webhook_url` | null | Webhook URL for real-time alerts |
| `display` | false | Show live annotated video (needs monitor) |

**PPE class IDs:**
- 0 = Hardhat
- 1 = Safety Vest
- 2 = Gloves
- 3 = Goggles
- 4 = Boots

## Viewing Violations

```bash
# Live violation feed
tail -f /var/log/haven-monitor/violations.jsonl

# Count today's violations
grep $(date +%Y-%m-%d) /var/log/haven-monitor/violations.jsonl | wc -l
```

## Troubleshooting

| Problem | Fix |
|---------|-----|
| Camera not detected | Run `libcamera-hello` to verify camera is connected |
| Service won't start | Check `journalctl -u haven-monitor -xe` |
| Slow inference | Lower `inference_fps` in config |
| Too many false violations | Raise `confidence_threshold` or `containment_threshold` |
| Missing alerts | Check `webhook_url` in config and network connectivity |
| picamera2 not found | Run `sudo apt-get install python3-picamera2` |

## Service Commands

```bash
sudo systemctl start haven-monitor    # Start
sudo systemctl stop haven-monitor     # Stop
sudo systemctl restart haven-monitor  # Restart
sudo systemctl status haven-monitor   # Status
journalctl -u haven-monitor -f        # Live logs
```
