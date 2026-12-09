"""Tests for the benchmark module (Priority 1)."""
import json
import numpy as np
import pytest

from modules.benchmark import (
    BenchmarkSample,
    EvaluationMetrics,
    BenchmarkSummary,
    compute_confusion_matrix,
    compute_metrics,
    evaluate_sample,
    aggregate_metrics,
    create_sample_metadata,
    create_geographic_splits,
    save_splits,
    load_splits,
)


def test_compute_confusion_matrix_perfect_match():
    """Test confusion matrix with perfect prediction."""
    pred = np.array([[255, 0], [0, 255]], dtype=np.uint8)
    truth = np.array([[255, 0], [0, 255]], dtype=np.uint8)
    tp, fp, fn, tn = compute_confusion_matrix(pred, truth)
    assert tp == 2
    assert fp == 0
    assert fn == 0
    assert tn == 2


def test_compute_confusion_matrix_all_wrong():
    """Test confusion matrix with completely wrong prediction."""
    pred = np.array([[255, 255], [255, 255]], dtype=np.uint8)
    truth = np.array([[0, 0], [0, 0]], dtype=np.uint8)
    tp, fp, fn, tn = compute_confusion_matrix(pred, truth)
    assert tp == 0
    assert fp == 4
    assert fn == 0
    assert tn == 0


def test_compute_confusion_matrix_with_valid_mask():
    """Test confusion matrix with valid mask restricting evaluation area."""
    pred = np.array([[255, 0], [0, 255]], dtype=np.uint8)
    truth = np.array([[255, 0], [0, 255]], dtype=np.uint8)
    valid = np.array([[255, 0], [255, 255]], dtype=np.uint8)
    tp, fp, fn, tn = compute_confusion_matrix(pred, truth, valid)
    assert tp == 2
    assert fp == 0
    assert fn == 0
    assert tn == 2  # Valid pixels: (0,0)=match, (0,1)=invalid, (1,0)=invalid, (1,1)=match -> 2 TN


def test_compute_metrics():
    """Test metric computation from confusion matrix values."""
    m = compute_metrics(10, 0, 0, 10)
    assert m["precision"] == 1.0
    assert m["recall"] == 1.0
    assert m["f1_score"] == 1.0
    assert m["iou"] == 1.0

    m = compute_metrics(0, 5, 5, 10)
    assert m["precision"] == 0.0
    assert m["recall"] == 0.0
    assert m["f1_score"] == 0.0
    assert m["iou"] == 0.0

    m = compute_metrics(5, 5, 5, 5)
    assert m["precision"] == 0.5
    assert m["recall"] == 0.5
    assert m["f1_score"] == 0.5
    assert m["iou"] == pytest.approx(0.3333, rel=0.01)


def test_evaluate_sample_no_ground_truth():
    """Test evaluate_sample returns None when no ground truth."""
    sample = BenchmarkSample(
        sample_id="test_001",
        parcel_id=1,
        old_image_path="old.png",
        recent_image_path="recent.png",
        ground_truth_path=None,
        acquisition_date_old=None,
        acquisition_date_recent=None,
        crs=None,
        resolution_m_per_px=None,
        split="test",
        dataset_name="test",
        annotations={}
    )
    pred_mask = np.zeros((100, 100), dtype=np.uint8)
    pred_mask[10:20, 10:20] = 255
    result = evaluate_sample(sample, pred_mask, None)
    assert result is None


def test_evaluate_sample_with_ground_truth():
    """Test evaluate_sample with matching ground truth."""
    import tempfile
    import cv2
    from pathlib import Path

    with tempfile.TemporaryDirectory() as tmpdir:
        gt_path = Path(tmpdir) / "gt.png"
        gt_mask = np.zeros((100, 100), dtype=np.uint8)
        gt_mask[10:20, 10:20] = 255
        cv2.imwrite(str(gt_path), gt_mask)

        sample = BenchmarkSample(
            sample_id="test_001",
            parcel_id=1,
            old_image_path="old.png",
            recent_image_path="recent.png",
            ground_truth_path=str(gt_path),
            acquisition_date_old=None,
            acquisition_date_recent=None,
            crs=None,
            resolution_m_per_px=None,
            split="test",
            dataset_name="test",
            annotations={}
        )
        pred_mask = np.zeros((100, 100), dtype=np.uint8)
        pred_mask[10:20, 10:20] = 255
        result = evaluate_sample(sample, pred_mask, None)

        assert result is not None
        assert result.sample_id == "test_001"
        assert result.true_positives == 100
        assert result.false_positives == 0
        assert result.false_negatives == 0
        assert result.precision == 1.0
        assert result.recall == 1.0
        assert result.f1_score == 1.0
        assert result.iou == 1.0


def test_aggregate_metrics():
    """Test aggregation of multiple evaluation results."""
    evals = [
        EvaluationMetrics(
            sample_id="s1", parcel_id=1,
            true_positives=10, false_positives=2, false_negatives=3, true_negatives=85,
            precision=0.833, recall=0.769, f1_score=0.8, iou=0.667,
            change_percentage_predicted=12.0, change_percentage_ground_truth=13.0,
            evaluated_at="2024-01-01", alignment_method="ORB+RANSAC"
        ),
        EvaluationMetrics(
            sample_id="s2", parcel_id=1,
            true_positives=20, false_positives=5, false_negatives=5, true_negatives=70,
            precision=0.8, recall=0.8, f1_score=0.8, iou=0.667,
            change_percentage_predicted=25.0, change_percentage_ground_truth=25.0,
            evaluated_at="2024-01-01", alignment_method="ORB+RANSAC"
        ),
        EvaluationMetrics(
            sample_id="s3", parcel_id=2,
            true_positives=5, false_positives=1, false_negatives=2, true_negatives=92,
            precision=0.833, recall=0.714, f1_score=0.769, iou=0.625,
            change_percentage_predicted=7.0, change_percentage_ground_truth=7.0,
            evaluated_at="2024-01-01", alignment_method="ORB+RANSAC"
        ),
    ]

    summary = aggregate_metrics(evals, "test_dataset")

    assert summary.dataset_name == "test_dataset"
    assert summary.evaluated_samples == 3
    assert summary.overall_precision == pytest.approx(0.818, rel=0.01)
    assert summary.overall_recall == pytest.approx(0.778, rel=0.01)
    assert 1 in summary.per_parcel_metrics
    assert 2 in summary.per_parcel_metrics
    assert summary.per_parcel_metrics[1]["samples"] == 2
    assert summary.per_parcel_metrics[2]["samples"] == 1


def test_create_geographic_splits():
    """Test geographic/parcel-based splitting prevents data leakage."""
    samples = [
        {"sample_id": "s1", "parcel_id": 1},
        {"sample_id": "s2", "parcel_id": 1},
        {"sample_id": "s3", "parcel_id": 2},
        {"sample_id": "s4", "parcel_id": 3},
        {"sample_id": "s5", "parcel_id": 3},
        {"sample_id": "s6", "parcel_id": 4},
    ]

    splits = create_geographic_splits(samples, train_ratio=0.5, val_ratio=0.25, test_ratio=0.25)

    for split_name, split_samples in splits.items():
        parcel_ids = set()
        for s in samples:
            if s["sample_id"] in split_samples:
                parcel_ids.add(s["parcel_id"])
        for other_name, other_samples in splits.items():
            if other_name != split_name:
                for s in samples:
                    if s["sample_id"] in other_samples:
                        assert s["parcel_id"] not in parcel_ids

    total = sum(len(v) for v in splits.values())
    assert total == 6


def test_save_and_load_splits(tmp_path):
    """Test saving and loading splits JSON."""
    splits = {
        "train": ["s1", "s2"],
        "val": ["s3"],
        "test": ["s4", "s5"]
    }
    save_splits(splits, tmp_path)
    loaded = load_splits(tmp_path / "splits.json")
    assert loaded == splits


def test_create_sample_metadata():
    """Test creating standardized sample metadata."""
    meta = create_sample_metadata(
        sample_id="test_001",
        parcel_id=1,
        old_image="old.tif",
        recent_image="recent.tif",
        ground_truth="gt.png",
        acquisition_old="2020-01-01",
        acquisition_recent="2021-01-01",
        crs="EPSG:32631",
        resolution=10.0,
        split="test",
        dataset="TEST",
        extra={"source": "manual"}
    )

    assert meta["sample_id"] == "test_001"
    assert meta["parcel_id"] == 1
    assert meta["dataset"] == "TEST"
    assert meta["split"] == "test"
    assert meta["annotations"]["source"] == "manual"
    assert "created_at" in meta


if __name__ == "__main__":
    pytest.main([__file__, "-v"])