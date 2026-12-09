"""
Benchmark blueprint (Priority 1): Ground-truth evaluation dashboard.

Displays benchmark datasets, evaluation status, and metrics.
Shows "Not evaluated" when ground truth is unavailable.
"""
import json
import logging
from datetime import datetime
from pathlib import Path

from flask import (Blueprint, current_app, flash, jsonify, redirect,
                   render_template, request, url_for)
from flask_login import current_user, login_required

from database.db import db
from database.models import AnalysisResult, LandParcel
from modules.benchmark import (BenchmarkSample, BenchmarkSummary,
                               EvaluationMetrics, aggregate_metrics,
                               compute_confusion_matrix, compute_metrics,
                               create_geographic_splits, evaluate_sample,
                               export_metrics_csv, export_metrics_json,
                               export_summary_json, load_ground_truth_mask,
                               load_sample_metadata, load_splits,
                               plot_change_comparison, plot_confusion_matrix,
                               plot_metrics_comparison, save_sample_metadata,
                               save_splits)
from modules.pipeline import run_analysis
from modules.preprocessing import ImageError
from modules.storage import StorageError
from routes.helpers import get_parcel_or_denied, scope_parcels

benchmark_bp = Blueprint("benchmark", __name__, url_prefix="/benchmark")
logger = logging.getLogger(__name__)


def get_benchmark_root() -> Path:
    """Get benchmark root directory, creating if needed."""
    root = Path(__file__).resolve().parents[1] / "datasets" / "land_change_benchmark"
    root.mkdir(parents=True, exist_ok=True)
    (root / "metadata").mkdir(exist_ok=True)
    (root / "splits").mkdir(exist_ok=True)
    return root


@benchmark_bp.route("/")
@login_required
def index():
    """Benchmark dashboard - list datasets and evaluation status."""
    root = get_benchmark_root()
    metadata_dir = root / "metadata"
    splits_dir = root / "splits"

    datasets = {}
    for meta_file in metadata_dir.glob("*.json"):
        try:
            meta = json.loads(meta_file.read_text())
            ds = meta.get("dataset", "unknown")
            if ds not in datasets:
                datasets[ds] = {"samples": [], "evaluated": 0, "total": 0}
            datasets[ds]["samples"].append(meta)
            datasets[ds]["total"] += 1
            if meta.get("ground_truth_mask"):
                datasets[ds]["evaluated"] += 1
        except Exception as exc:
            logger.warning("Failed to read metadata %s: %s", meta_file, exc)

    results_dir = Path(current_app.config.get("OUTPUT_FOLDER", "outputs")) / "benchmark_results"
    latest_summary = None
    if results_dir.exists():
        summary_files = sorted(results_dir.glob("summary_*.json"))
        if summary_files:
            try:
                latest_summary = json.loads(summary_files[-1].read_text())
            except Exception:
                pass

    return render_template("benchmark/index.html",
                           datasets=datasets,
                           latest_summary=latest_summary)

@benchmark_bp.route("/dataset/<dataset_name>")
@login_required
def dataset_detail(dataset_name):
    """Show samples for a specific dataset."""
    root = get_benchmark_root()
    metadata_dir = root / "metadata"

    samples = []
    for meta_file in metadata_dir.glob("*.json"):
        try:
            meta = json.loads(meta_file.read_text())
            if meta.get("dataset") == dataset_name:
                samples.append(meta)
        except Exception:
            pass

    splits = {"train": [], "val": [], "test": []}
    splits_file = root / "splits" / "splits.json"
    if splits_file.exists():
        try:
            splits = json.loads(splits_file.read_text())
        except Exception:
            pass

    return render_template("benchmark/dataset.html",
                           dataset_name=dataset_name,
                           samples=samples,
                           splits=splits)


@benchmark_bp.route("/evaluate/<dataset_name>", methods=["POST"])
@login_required
def evaluate_dataset(dataset_name):
    """Run evaluation on a dataset using current pipeline."""
    root = get_benchmark_root()
    metadata_dir = root / "metadata"
    old_dir = root / "old_images"
    recent_dir = root / "recent_images"

    samples = []
    for meta_file in metadata_dir.glob("*.json"):
        try:
            meta = json.loads(meta_file.read_text())
            if meta.get("dataset") == dataset_name and meta.get("ground_truth_mask"):
                samples.append(meta)
        except Exception:
            pass

    if not samples:
        flash("No samples with ground truth found for this dataset.", "warning")
        return redirect(url_for("benchmark.dataset_detail", dataset_name=dataset_name))

    storage = current_app.extensions["geosage_storage"]
    output_dir = Path(current_app.config["HEATMAP_FOLDER"]).parent / "benchmark_eval"
    output_dir.mkdir(parents=True, exist_ok=True)

    evaluations = []
    for meta in samples:
        sample_id = meta["sample_id"]
        try:
            old_bytes = storage.read_bytes(meta["old_image"])
            recent_bytes = storage.read_bytes(meta["recent_image"])

            result = run_analysis(
                old_bytes, recent_bytes, output_dir, f"bench_{sample_id}",
                storage=storage
            )

            if result["status"] != "ok":
                logger.warning("Analysis failed for %s: %s", sample_id, result.get("reason"))
                continue

            predicted_mask = result["change"]["change_mask"] if "change" in result else None
            if predicted_mask is None:
                continue

            gt_path = meta["ground_truth_mask"]
            if not Path(gt_path).is_absolute():
                gt_path = str(root / gt_path)
            gt_mask = load_ground_truth_mask(gt_path)
            if gt_mask is None:
                continue

            valid_mask = result.get("registration", {}).get("overlap_mask")
            sample_obj = BenchmarkSample(
                sample_id=sample_id,
                parcel_id=meta.get("parcel_id"),
                old_image_path=meta["old_image"],
                recent_image_path=meta["recent_image"],
                ground_truth_path=gt_path,
                acquisition_date_old=meta.get("acquisition_date_old"),
                acquisition_date_recent=meta.get("acquisition_date_recent"),
                crs=meta.get("crs"),
                resolution_m_per_px=meta.get("resolution_m_per_px"),
                split=meta.get("split", "test"),
                dataset_name=dataset_name,
                annotations=meta.get("annotations", {})
            )

            eval_result = evaluate_sample(sample_obj, predicted_mask, valid_mask)
            if eval_result:
                evaluations.append(eval_result)

        except Exception as exc:
            logger.exception("Evaluation failed for sample %s", sample_id)

    if not evaluations:
        flash("No samples could be evaluated.", "danger")
        return redirect(url_for("benchmark.dataset_detail", dataset_name=dataset_name))

    summary = aggregate_metrics(evaluations, dataset_name)

    results_dir = Path(current_app.config.get("OUTPUT_FOLDER", "outputs")) / "benchmark_results"
    results_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    export_metrics_csv(evaluations, results_dir / f"metrics_{dataset_name}_{timestamp}.csv")
    export_metrics_json(evaluations, results_dir / f"metrics_{dataset_name}_{timestamp}.json")
    export_summary_json(summary, results_dir / f"summary_{dataset_name}_{timestamp}.json")

    plot_confusion_matrix(summary.confusion_matrix,
                          results_dir / f"confusion_{dataset_name}_{timestamp}.png")
    plot_metrics_comparison(evaluations,
                            results_dir / f"metrics_{dataset_name}_{timestamp}.png")
    plot_change_comparison(evaluations,
                           results_dir / f"change_{dataset_name}_{timestamp}.png")

    flash(f"Evaluation complete: {len(evaluations)} samples evaluated. "
          f"Overall F1: {summary.overall_f1:.3f}, IoU: {summary.overall_iou:.3f}", "success")

    return redirect(url_for("benchmark.results", dataset_name=dataset_name,
                            timestamp=timestamp))

@benchmark_bp.route("/results/<dataset_name>/<timestamp>")
@login_required
def results(dataset_name, timestamp):
    """Show evaluation results."""
    results_dir = Path(current_app.config.get("OUTPUT_FOLDER", "outputs")) / "benchmark_results"

    summary_path = results_dir / f"summary_{dataset_name}_{timestamp}.json"
    metrics_path = results_dir / f"metrics_{dataset_name}_{timestamp}.json"

    summary = None
    evaluations = []

    if summary_path.exists():
        try:
            summary = json.loads(summary_path.read_text())
        except Exception:
            pass

    if metrics_path.exists():
        try:
            evaluations = json.loads(metrics_path.read_text())
        except Exception:
            pass

    return render_template("benchmark/results.html",
                           dataset_name=dataset_name,
                           timestamp=timestamp,
                           summary=summary,
                           evaluations=evaluations,
                           confusion_img=f"confusion_{dataset_name}_{timestamp}.png",
                           metrics_img=f"metrics_{dataset_name}_{timestamp}.png",
                           change_img=f"change_{dataset_name}_{timestamp}.png")


@benchmark_bp.route("/api/datasets")
@login_required
def api_datasets():
    """API endpoint for dataset list."""
    root = get_benchmark_root()
    metadata_dir = root / "metadata"

    datasets = {}
    for meta_file in metadata_dir.glob("*.json"):
        try:
            meta = json.loads(meta_file.read_text())
            ds = meta.get("dataset", "unknown")
            if ds not in datasets:
                datasets[ds] = {"count": 0, "with_ground_truth": 0}
            datasets[ds]["count"] += 1
            if meta.get("ground_truth_mask"):
                datasets[ds]["with_ground_truth"] += 1
        except Exception:
            pass

    return jsonify(datasets=datasets)


@benchmark_bp.route("/api/evaluate/<dataset_name>", methods=["POST"])
@login_required
def api_evaluate(dataset_name):
    """API endpoint to trigger evaluation (returns job status)."""
    return jsonify({"status": "started", "redirect": url_for("benchmark.evaluate_dataset", dataset_name=dataset_name)})