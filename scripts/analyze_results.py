"""
Haven PPE Training Results Analysis

Parses training results CSV files, plots loss curves (train vs val for
box, cls, dfl losses), identifies convergence status, flags overfitting,
and prints actionable recommendations.

Searches for results in:
  - training/results.csv (v3 / current run)
  - Haven_v2/results.csv, Haven_v3/results.csv (prior runs if present)
  - training/v4/results.csv (v4 run if present)

Plots are saved to scripts/output/.

Usage:
    python scripts/analyze_results.py [--results training/results.csv] [--all]
"""

import argparse
import csv
import sys
from pathlib import Path

# Defer matplotlib import so help text works without it installed
PLOT_AVAILABLE = True
try:
    import matplotlib
    matplotlib.use("Agg")  # Non-interactive backend for headless use
    import matplotlib.pyplot as plt
except ImportError:
    PLOT_AVAILABLE = False


def find_results_files() -> dict[str, Path]:
    """Discover all results.csv files across training runs."""
    candidates = {
        "v3 (50ep)": Path("training/results.csv"),
        "v2": Path("Haven_v2/results.csv"),
        "v3-alt": Path("Haven_v3/results.csv"),
        "v4": Path("training/v4/results.csv"),
    }
    return {name: path for name, path in candidates.items() if path.exists()}


def parse_results_csv(csv_path: Path) -> dict:
    """Parse an Ultralytics results.csv into a dict of column -> list of floats."""
    data = {}
    with open(csv_path, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            for key, val in row.items():
                key = key.strip()
                if key not in data:
                    data[key] = []
                try:
                    data[key].append(float(val.strip()))
                except (ValueError, AttributeError):
                    data[key].append(None)
    return data


def analyze_convergence(data: dict) -> dict:
    """Analyze loss trends for convergence and overfitting signals.

    Returns a dict with analysis results for each loss type.
    """
    analysis = {}

    loss_pairs = [
        ("box", "train/box_loss", "val/box_loss"),
        ("cls", "train/cls_loss", "val/cls_loss"),
        ("dfl", "train/dfl_loss", "val/dfl_loss"),
    ]

    for name, train_key, val_key in loss_pairs:
        train_vals = [v for v in data.get(train_key, []) if v is not None]
        val_vals = [v for v in data.get(val_key, []) if v is not None]

        if not train_vals or not val_vals:
            analysis[name] = {"status": "NO DATA"}
            continue

        info = {}

        # Check if train loss is still decreasing (last 10 epochs vs first 10)
        n = min(10, len(train_vals) // 3)
        if n >= 3:
            early_mean = sum(train_vals[:n]) / n
            late_mean = sum(train_vals[-n:]) / n
            info["train_still_decreasing"] = late_mean < early_mean * 0.98

            # Check last 5 epochs trend
            last5 = train_vals[-5:]
            if len(last5) >= 5:
                decreasing_steps = sum(1 for i in range(1, len(last5)) if last5[i] < last5[i-1])
                info["train_last5_decreasing"] = decreasing_steps >= 3

        # Check val loss trend in last 10 epochs
        if len(val_vals) >= 10:
            last10_val = val_vals[-10:]
            first5 = sum(last10_val[:5]) / 5
            last5_val = sum(last10_val[5:]) / 5
            info["val_increasing_late"] = last5_val > first5 * 1.02

        # Overfitting: train decreasing while val increasing
        info["overfitting"] = (
            info.get("train_still_decreasing", False) and
            info.get("val_increasing_late", False)
        )

        # Convergence: neither train nor val improving meaningfully
        if len(train_vals) >= 10:
            last10_train = train_vals[-10:]
            train_range = max(last10_train) - min(last10_train)
            train_scale = sum(last10_train) / len(last10_train)
            info["converged"] = (train_range / max(train_scale, 1e-6)) < 0.02

        info["final_train"] = train_vals[-1]
        info["final_val"] = val_vals[-1] if val_vals else None
        info["best_val"] = min(val_vals) if val_vals else None
        info["best_val_epoch"] = val_vals.index(min(val_vals)) + 1 if val_vals else None

        analysis[name] = info

    return analysis


def plot_losses(data: dict, label: str, output_dir: Path):
    """Generate loss curve plots and save to output_dir."""
    if not PLOT_AVAILABLE:
        print("WARNING: matplotlib not available, skipping plots")
        return

    output_dir.mkdir(parents=True, exist_ok=True)
    epochs = data.get("epoch", list(range(1, len(data.get("train/box_loss", [])) + 1)))

    loss_pairs = [
        ("Box Loss", "train/box_loss", "val/box_loss"),
        ("Classification Loss", "train/cls_loss", "val/cls_loss"),
        ("DFL Loss", "train/dfl_loss", "val/dfl_loss"),
    ]

    # Combined plot
    fig, axes = plt.subplots(1, 3, figsize=(18, 5))
    fig.suptitle(f"Haven PPE Training Loss Curves — {label}", fontsize=14)

    for ax, (title, train_key, val_key) in zip(axes, loss_pairs):
        train_vals = data.get(train_key, [])
        val_vals = data.get(val_key, [])
        ep = list(range(1, len(train_vals) + 1))

        if train_vals:
            ax.plot(ep, train_vals, label="Train", linewidth=1.5)
        if val_vals:
            ax.plot(ep[:len(val_vals)], val_vals, label="Val", linewidth=1.5)

        ax.set_title(title)
        ax.set_xlabel("Epoch")
        ax.set_ylabel("Loss")
        ax.legend()
        ax.grid(True, alpha=0.3)

    plt.tight_layout()
    plot_path = output_dir / f"loss_curves_{label.replace(' ', '_').lower()}.png"
    plt.savefig(plot_path, dpi=150)
    plt.close()
    print(f"  Saved: {plot_path}")

    # Metrics plot
    metric_keys = [
        ("mAP@50", "metrics/mAP50(B)"),
        ("mAP@50-95", "metrics/mAP50-95(B)"),
        ("Precision", "metrics/precision(B)"),
        ("Recall", "metrics/recall(B)"),
    ]

    fig, axes = plt.subplots(1, 4, figsize=(20, 5))
    fig.suptitle(f"Haven PPE Training Metrics — {label}", fontsize=14)

    for ax, (title, key) in zip(axes, metric_keys):
        vals = data.get(key, [])
        if vals:
            ep = list(range(1, len(vals) + 1))
            ax.plot(ep, vals, linewidth=1.5, color="green")
            ax.set_title(title)
            ax.set_xlabel("Epoch")
            ax.set_ylabel(title)
            ax.grid(True, alpha=0.3)
            if vals:
                best = max(v for v in vals if v is not None)
                ax.axhline(y=best, color="red", linestyle="--", alpha=0.5, label=f"Best: {best:.3f}")
                ax.legend()

    plt.tight_layout()
    metrics_path = output_dir / f"metrics_{label.replace(' ', '_').lower()}.png"
    plt.savefig(metrics_path, dpi=150)
    plt.close()
    print(f"  Saved: {metrics_path}")


def print_summary(data: dict, analysis: dict, label: str):
    """Print a text summary of training analysis."""
    epochs = data.get("epoch", [])
    num_epochs = len(epochs)

    print(f"\n{'=' * 60}")
    print(f"ANALYSIS: {label} ({num_epochs} epochs)")
    print(f"{'=' * 60}")

    # Final metrics
    metrics = {
        "mAP@50": data.get("metrics/mAP50(B)", [None])[-1],
        "mAP@50-95": data.get("metrics/mAP50-95(B)", [None])[-1],
        "Precision": data.get("metrics/precision(B)", [None])[-1],
        "Recall": data.get("metrics/recall(B)", [None])[-1],
    }
    print("\nFinal Metrics:")
    for name, val in metrics.items():
        if val is not None:
            print(f"  {name:15s}: {val:.4f}")

    # Best metrics
    for key_name, key in [("mAP@50", "metrics/mAP50(B)"), ("mAP@50-95", "metrics/mAP50-95(B)")]:
        vals = [v for v in data.get(key, []) if v is not None]
        if vals:
            best = max(vals)
            best_ep = vals.index(best) + 1
            print(f"  Best {key_name:10s}: {best:.4f} (epoch {best_ep})")

    # Loss analysis
    print("\nLoss Analysis:")
    for name, info in analysis.items():
        if info.get("status") == "NO DATA":
            print(f"  {name}: no data")
            continue

        status_parts = []
        if info.get("overfitting"):
            status_parts.append("OVERFITTING")
        elif info.get("converged"):
            status_parts.append("CONVERGED")
        elif info.get("train_still_decreasing"):
            status_parts.append("STILL IMPROVING")
        else:
            status_parts.append("STABLE")

        status = " | ".join(status_parts)
        print(f"  {name:5s}: {status}")
        print(f"         train={info.get('final_train', '?'):.4f}  val={info.get('final_val', '?'):.4f}  best_val={info.get('best_val', '?'):.4f} (ep {info.get('best_val_epoch', '?')})")

    # Recommendations
    print("\nRecommendations:")
    recommendations = []

    any_overfitting = any(info.get("overfitting") for info in analysis.values())
    any_improving = any(info.get("train_still_decreasing") for info in analysis.values())
    all_converged = all(info.get("converged", False) for info in analysis.values() if info.get("status") != "NO DATA")

    if any_overfitting:
        recommendations.append("- Overfitting detected: increase dropout, add mixup/copy_paste augmentation")
        recommendations.append("- Consider reducing lr0 or using cosine LR schedule")
        if analysis.get("cls", {}).get("overfitting"):
            recommendations.append("- cls_loss specifically overfitting: increase cls loss weight or add more diverse training data")

    if any_improving and not all_converged:
        recommendations.append("- Losses still decreasing: model has not converged, train for more epochs")
        remaining_improvement = "significant" if not any_overfitting else "limited (due to overfitting)"
        recommendations.append(f"- Expected remaining improvement: {remaining_improvement}")

    if all_converged:
        recommendations.append("- Model appears converged. Further training unlikely to help.")
        recommendations.append("- To improve further: try larger model, more data, or higher resolution")

    if not recommendations:
        recommendations.append("- Training looks healthy. Continue monitoring val loss for overfitting signs.")

    for r in recommendations:
        print(f"  {r}")


def main():
    parser = argparse.ArgumentParser(
        description="Analyze Haven PPE training results: loss curves, convergence, overfitting"
    )
    parser.add_argument(
        "--results", default=None,
        help="Path to a specific results.csv (default: auto-discover)"
    )
    parser.add_argument(
        "--all", action="store_true",
        help="Analyze all discovered results files"
    )
    parser.add_argument(
        "--output", default="scripts/output",
        help="Output directory for plots (default: scripts/output)"
    )
    args = parser.parse_args()

    output_dir = Path(args.output)

    if args.results:
        results_files = {"manual": Path(args.results)}
    else:
        results_files = find_results_files()

    if not results_files:
        print("ERROR: No results.csv files found.")
        print("Searched: training/results.csv, Haven_v2/results.csv, Haven_v3/results.csv, training/v4/results.csv")
        sys.exit(1)

    print("=" * 60)
    print("HAVEN PPE TRAINING RESULTS ANALYSIS")
    print("=" * 60)
    print(f"Found {len(results_files)} results file(s):")
    for name, path in results_files.items():
        print(f"  {name}: {path}")

    for name, path in results_files.items():
        data = parse_results_csv(path)
        analysis = analyze_convergence(data)

        print_summary(data, analysis, name)
        plot_losses(data, name, output_dir)

        if not args.all and len(results_files) > 1:
            # Only analyze the first/primary one unless --all is specified
            break

    print(f"\nPlots saved to: {output_dir}/")
    print("Analysis complete.")


if __name__ == "__main__":
    main()
