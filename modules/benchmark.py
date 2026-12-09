"""
GeoSage - Ground-Truth Benchmarking Framework (Priority 1).

Provides evaluation metrics for change detection against manually labeled
ground-truth masks. Designed for real-world validation, not synthetic tests.

Key principles:
- No fabricated accuracy claims
- Parcel/geographic split to prevent data leakage
- Honest reporting: "Not evaluated" when ground truth unavailable
- Metrics: Precision, Recall, F1, IoU, TP/FP/FN/TN, Confusion Matrix
"""
import json
import logging
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

logger = logging.getLogger(__name__)

# --- Data structures -----------------------------------------------------------


@dataclass
class BenchmarkSample:
    """One benchmark sample: old image, recent image, ground-truth mask, metadata."""
    sample_id: str
    parcel_id: Optional[int]
    old_image_path: str
    recent_image_path: str
    ground_truth_path: Optional[str]
    acquisition_date_old: Optional[str]
    acquisition_date_recent: Optional[str]
    crs: Optional[str]
    resolution_m_per_px: Optional[float]
    split: str  # "train" | "test" | "val"
    dataset_name: str
    annotations: Dict  # additional annotation info


@dataclass
class EvaluationMetrics:
    """Per-image evaluation metrics."""
    sample_id: str
    parcel_id: Optional[int]
    true_positives: int
    false_positives: int
    false_negatives: int
    true_negatives: int
    precision: float
    recall: float
    f1_score: float
    iou: float
    change_percentage_predicted: float
    change_percentage_ground_truth: float
    evaluated_at: str
    alignment_method: str


@dataclass
class BenchmarkSummary:
    """Aggregated benchmark results."""
    dataset_name: str
    total_samples: int
    evaluated_samples: int
    train_samples: int
    test_samples: int
    val_samples: int
    overall_precision: float
    overall_recall: float
    overall_f1: float
    overall_iou: float
    per_parcel_metrics: Dict[int, Dict]
    confusion_matrix: List[List[int]]
    generated_at: str

# --- Core evaluation functions -------------------------------------------------


def load_ground_truth_mask(path: str) -> Optional[np.ndarray]:
    """Load ground-truth mask as binary (0/255) uint8 array."""
    if not path or not Path(path).exists():
        return None
    mask = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
    if mask is None:
        logger.warning("Failed to load ground truth: %s", path)
        return None
    # Ensure binary: any non-zero -> 255
    _, binary = cv2.threshold(mask, 1, 255, cv2.THRESH_BINARY)
    return binary.astype(np.uint8)


def compute_confusion_matrix(
    predicted_mask: np.ndarray,
    ground_truth_mask: np.ndarray,
    valid_mask: Optional[np.ndarray] = None
) -> Tuple[int, int, int, int]:
    """Compute TP, FP, FN, TN for binary change detection."""
    if predicted_mask.shape != ground_truth_mask.shape:
        raise ValueError("Mask shapes must match")

    pred = (predicted_mask > 0)
    truth = (ground_truth_mask > 0)

    if valid_mask is not None:
        valid = (valid_mask > 0)
        pred = pred & valid
        truth = truth & valid

    tp = int(np.count_nonzero(pred & truth))
    fp = int(np.count_nonzero(pred & (~truth)))
    fn = int(np.count_nonzero((~pred) & truth))
    tn = int(np.count_nonzero((~pred) & (~truth)))

    return tp, fp, fn, tn

def compute_metrics(tp: int, fp: int, fn: int, tn: int) -> Dict[str, Optional[float]]:
    """Compute precision, recall, F1, IoU from confusion matrix values."""
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)
          if (precision + recall) > 0 else 0.0)
    iou = tp / (tp + fp + fn) if (tp + fp + fn) > 0 else 0.0

    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1_score": round(f1, 4),
        "iou": round(iou, 4),
    }


def evaluate_sample(
    sample: BenchmarkSample,
    predicted_mask: np.ndarray,
    valid_mask: Optional[np.ndarray],
    alignment_method: str = "ORB+RANSAC"
) -> Optional[EvaluationMetrics]:
    """Evaluate one benchmark sample against its ground truth."""
    gt_mask = load_ground_truth_mask(sample.ground_truth_path) if sample.ground_truth_path else None
    if gt_mask is None:
        return None

    if predicted_mask.shape != gt_mask.shape:
        logger.warning(
            "Shape mismatch for sample %s: pred %s vs gt %s",
            sample.sample_id, predicted_mask.shape, gt_mask.shape
        )
        predicted_mask = cv2.resize(
            predicted_mask, (gt_mask.shape[1], gt_mask.shape[0]),
            interpolation=cv2.INTER_NEAREST
        )

    tp, fp, fn, tn = compute_confusion_matrix(predicted_mask, gt_mask, valid_mask)
    metrics = compute_metrics(tp, fp, fn, tn)

    pred_change_pct = float(np.count_nonzero(predicted_mask > 0)) / predicted_mask.size * 100
    gt_change_pct = float(np.count_nonzero(gt_mask > 0)) / gt_mask.size * 100

    return EvaluationMetrics(
        sample_id=sample.sample_id,
        parcel_id=sample.parcel_id,
        true_positives=tp,
        false_positives=fp,
        false_negatives=fn,
        true_negatives=tn,
        precision=metrics["precision"],
        recall=metrics["recall"],
        f1_score=metrics["f1_score"],
        iou=metrics["iou"],
        change_percentage_predicted=round(pred_change_pct, 2),
        change_percentage_ground_truth=round(gt_change_pct, 2),
        evaluated_at=datetime.now().isoformat(),
        alignment_method=alignment_method,
    )


def aggregate_metrics(
    evaluations: List[EvaluationMetrics],
    dataset_name: str
) -> BenchmarkSummary:
    """Aggregate per-image metrics into overall benchmark summary."""
    if not evaluations:
        return BenchmarkSummary(
            dataset_name=dataset_name,
            total_samples=0,
            evaluated_samples=0,
            train_samples=0,
            test_samples=0,
            val_samples=0,
            overall_precision=0.0,
            overall_recall=0.0,
            overall_f1=0.0,
            overall_iou=0.0,
            per_parcel_metrics={},
            confusion_matrix=[[0, 0], [0, 0]],
            generated_at=datetime.now().isoformat(),
        )

    total_tp = sum(e.true_positives for e in evaluations)
    total_fp = sum(e.false_positives for e in evaluations)
    total_fn = sum(e.false_negatives for e in evaluations)
    total_tn = sum(e.true_negatives for e in evaluations)

    overall = compute_metrics(total_tp, total_fp, total_fn, total_tn)

    per_parcel = {}
    for eval_m in evaluations:
        pid = eval_m.parcel_id
        if pid is None:
            continue
        if pid not in per_parcel:
            per_parcel[pid] = {"tp": 0, "fp": 0, "fn": 0, "tn": 0, "count": 0}
        per_parcel[pid]["tp"] += eval_m.true_positives
        per_parcel[pid]["fp"] += eval_m.false_positives
        per_parcel[pid]["fn"] += eval_m.false_negatives
        per_parcel[pid]["tn"] += eval_m.true_negatives
        per_parcel[pid]["count"] += 1

    per_parcel_metrics = {}
    for pid, counts in per_parcel.items():
        m = compute_metrics(counts["tp"], counts["fp"], counts["fn"], counts["tn"])
        per_parcel_metrics[pid] = {
            **m,
            "samples": counts["count"],
            "tp": counts["tp"],
            "fp": counts["fp"],
            "fn": counts["fn"],
            "tn": counts["tn"],
        }

    confusion = [[total_tn, total_fp], [total_fn, total_tp]]

    return BenchmarkSummary(
        dataset_name=dataset_name,
        total_samples=len(evaluations),
        evaluated_samples=len(evaluations),
        train_samples=0,
        test_samples=0,
        val_samples=0,
        overall_precision=overall["precision"],
        overall_recall=overall["recall"],
        overall_f1=overall["f1_score"],
        overall_iou=overall["iou"],
        per_parcel_metrics=per_parcel_metrics,
        confusion_matrix=confusion,
        generated_at=datetime.now().isoformat(),
    )

# --- Export functions ----------------------------------------------------------


def export_metrics_csv(evaluations: List[EvaluationMetrics], output_path: Path) -> None:
    """Export per-image metrics to CSV."""
    import csv
    fieldnames = [
        "sample_id", "parcel_id", "true_positives", "false_positives",
        "false_negatives", "true_negatives", "precision", "recall",
        "f1_score", "iou", "change_percentage_predicted",
        "change_percentage_ground_truth", "evaluated_at", "alignment_method"
    ]
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for e in evaluations:
            writer.writerow(asdict(e))


def export_metrics_json(evaluations: List[EvaluationMetrics], output_path: Path) -> None:
    """Export per-image metrics to JSON."""
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump([asdict(e) for e in evaluations], f, indent=2)


def export_summary_json(summary: BenchmarkSummary, output_path: Path) -> None:
    """Export benchmark summary to JSON."""
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(asdict(summary), f, indent=2)


# --- Visualization -------------------------------------------------------------


def plot_confusion_matrix(
    confusion: List[List[int]],
    output_path: Path,
    title: str = "Confusion Matrix"
) -> None:
    """Generate and save confusion matrix heatmap."""
    fig, ax = plt.subplots(figsize=(6, 5))
    matrix = np.array(confusion)
    im = ax.imshow(matrix, cmap="Blues")

    ax.set_xticks([0, 1])
    ax.set_yticks([0, 1])
    ax.set_xticklabels(["Predicted: No Change", "Predicted: Change"])
    ax.set_yticklabels(["Actual: No Change", "Actual: Change"])
    ax.set_title(title)

    for i in range(2):
        for j in range(2):
            ax.text(j, i, f"{matrix[i, j]:,}", ha="center", va="center",
                    color="white" if matrix[i, j] > matrix.max() / 2 else "black")

    plt.colorbar(im, ax=ax)
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close()


def plot_metrics_comparison(
    evaluations: List[EvaluationMetrics],
    output_path: Path
) -> None:
    """Plot precision, recall, F1, IoU per sample."""
    if not evaluations:
        return

    sample_ids = [e.sample_id for e in evaluations]
    precisions = [e.precision or 0 for e in evaluations]
    recalls = [e.recall or 0 for e in evaluations]
    f1s = [e.f1_score or 0 for e in evaluations]
    ious = [e.iou or 0 for e in evaluations]

    fig, ax = plt.subplots(figsize=(10, 5))
    x = np.arange(len(sample_ids))
    width = 0.2

    ax.bar(x - 1.5*width, precisions, width, label="Precision", color="#1fbf75")
    ax.bar(x - 0.5*width, recalls, width, label="Recall", color="#38c6d9")
    ax.bar(x + 0.5*width, f1s, width, label="F1", color="#0d1b2a")
    ax.bar(x + 1.5*width, ious, width, label="IoU", color="#5a6b7b")

    ax.set_xticks(x)
    ax.set_xticklabels(sample_ids, rotation=45, ha="right")
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Score")
    ax.set_title("Per-Sample Evaluation Metrics")
    ax.legend()
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close()


def plot_change_comparison(
    evaluations: List[EvaluationMetrics],
    output_path: Path
) -> None:
    """Plot predicted vs ground-truth change percentage."""
    if not evaluations:
        return

    sample_ids = [e.sample_id for e in evaluations]
    pred = [e.change_percentage_predicted for e in evaluations]
    gt = [e.change_percentage_ground_truth for e in evaluations]

    fig, ax = plt.subplots(figsize=(10, 5))
    x = np.arange(len(sample_ids))
    width = 0.35

    ax.bar(x - width/2, pred, width, label="Predicted", color="#1fbf75", alpha=0.8)
    ax.bar(x + width/2, gt, width, label="Ground Truth", color="#38c6d9", alpha=0.8)

    ax.set_xticks(x)
    ax.set_xticklabels(sample_ids, rotation=45, ha="right")
    ax.set_ylabel("Change Percentage (%)")
    ax.set_title("Predicted vs Ground-Truth Change Percentage")
    ax.legend()
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close()

# --- Dataset management --------------------------------------------------------


def create_sample_metadata(
    sample_id: str,
    parcel_id: Optional[int],
    old_image: str,
    recent_image: str,
    ground_truth: Optional[str],
    acquisition_old: Optional[str],
    acquisition_recent: Optional[str],
    crs: Optional[str],
    resolution: Optional[float],
    split: str,
    dataset: str,
    extra: Optional[Dict] = None
) -> Dict:
    """Create standardized metadata dict for a benchmark sample."""
    return {
        "sample_id": sample_id,
        "parcel_id": parcel_id,
        "old_image": old_image,
        "recent_image": recent_image,
        "ground_truth_mask": ground_truth,
        "acquisition_date_old": acquisition_old,
        "acquisition_date_recent": acquisition_recent,
        "crs": crs,
        "resolution_m_per_px": resolution,
        "split": split,
        "dataset": dataset,
        "annotations": extra or {},
        "created_at": datetime.now().isoformat(),
    }


def save_sample_metadata(metadata: Dict, output_dir: Path) -> Path:
    """Save sample metadata as JSON."""
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"{metadata['sample_id']}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)
    return path


def load_sample_metadata(path: Path) -> Dict:
    """Load sample metadata from JSON."""
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def create_geographic_splits(
    samples: List[Dict],
    train_ratio: float = 0.7,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15
) -> Dict[str, List[str]]:
    """
    Split samples by parcel/geographic location to prevent data leakage.

    All images from the same parcel go to the same split.
    """
    assert abs(train_ratio + val_ratio + test_ratio - 1.0) < 1e-6

    # Group by parcel
    by_parcel: Dict[Optional[int], List[str]] = {}
    for s in samples:
        pid = s.get("parcel_id")
        by_parcel.setdefault(pid, []).append(s["sample_id"])

    parcel_ids = list(by_parcel.keys())
    np.random.shuffle(parcel_ids)

    n_train = int(len(parcel_ids) * train_ratio)
    n_val = int(len(parcel_ids) * val_ratio)

    train_parcels = parcel_ids[:n_train]
    val_parcels = parcel_ids[n_train:n_train + n_val]
    test_parcels = parcel_ids[n_train + n_val:]

    return {
        "train": [sid for pid in train_parcels for sid in by_parcel[pid]],
        "val": [sid for pid in val_parcels for sid in by_parcel[pid]],
        "test": [sid for pid in test_parcels for sid in by_parcel[pid]],
    }


def save_splits(splits: Dict[str, List[str]], output_dir: Path) -> None:
    """Save train/val/test splits to JSON."""
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "splits.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(splits, f, indent=2)


def load_splits(path: Path) -> Dict[str, List[str]]:
    """Load train/val/test splits from JSON."""
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)