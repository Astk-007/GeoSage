"""Synthetic stress and scalability checks; not real-world accuracy tests.

Run ``python -m benchmarks.advanced_validation`` from the repository root.
The benchmark uses generated images and reports measurements without
claiming field accuracy. Each performance case runs in a child process so
peak working-set figures are isolated per case.
"""
import argparse
import concurrent.futures
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np

from modules.change_detection import detect_changes


ROOT = Path(__file__).resolve().parents[1]


def _synthetic_scene(width=384, height=384, seed=42):
    rng = np.random.default_rng(seed)
    image = np.clip(
        rng.normal(110, 45, (height, width)), 0, 255
    ).astype(np.uint8)
    cv2.rectangle(image, (20, 20), (min(width - 10, 180), min(height - 10, 180)),
                  180, 3)
    cv2.circle(image, (min(width - 60, 280), min(height - 60, 90)),
               min(45, width // 8, height // 8), 35, 3)
    cv2.line(image, (10, height - 20), (width - 20, height // 2),
             220, 2)
    return image


def _environmental_cases(image):
    """Return post-alignment pairs with known generated target masks.

    All environmental-only cases have an empty synthetic target-change mask:
    the generator changes appearance, not the target object geometry.
    """
    height, width = image.shape
    unchanged = np.zeros_like(image)
    rng = np.random.default_rng(99)
    cases = [
        ("identical", image.copy(), unchanged.copy(), 1),
        ("uniform_lighting", cv2.convertScaleAbs(image, alpha=1.15, beta=18),
         unchanged.copy(), 30),
    ]

    for coverage, opacity, gap_days in ((0.25, 0.45, 90), (0.55, 0.65, 365)):
        cloud = np.full_like(image, 235)
        side_fraction = np.sqrt(coverage)
        patch_w = max(1, int(width * side_fraction))
        patch_h = max(1, int(height * side_fraction))
        x0 = (width - patch_w) // 2
        y0 = (height - patch_h) // 2
        cloud[y0:y0 + patch_h, x0:x0 + patch_w] = 255
        mask = np.zeros_like(image)
        mask[y0:y0 + patch_h, x0:x0 + patch_w] = 255
        overlaid = image.copy()
        overlaid[mask > 0] = (
            image[mask > 0] * (1 - opacity) + cloud[mask > 0] * opacity
        ).astype(np.uint8)
        cases.append((
            "cloud_coverage_%d" % int(coverage * 100),
            overlaid,
            unchanged.copy(), gap_days,
        ))

    shadow = image.copy()
    shadow_mask = np.zeros_like(image)
    cv2.ellipse(shadow_mask, (width // 2, height // 2),
                (width // 4, height // 7), -25, 0, 360, 255, -1)
    shadow[shadow_mask > 0] = (shadow[shadow_mask > 0] * 0.45).astype(np.uint8)
    cases.append(("shadow", shadow, unchanged.copy(), 180))

    vegetation = image.copy()
    vegetation_mask = np.zeros_like(image)
    cv2.rectangle(vegetation_mask, (width // 8, height // 2),
                  (width // 2, height - 10), 255, -1)
    seasonal_texture = rng.integers(
        25, 220, size=image.shape, dtype=np.uint8)
    vegetation[vegetation_mask > 0] = seasonal_texture[vegetation_mask > 0]
    cases.append(("seasonal_vegetation", vegetation, unchanged.copy(), 365))

    low_resolution = cv2.resize(
        image, (max(1, width // 2), max(1, height // 2)),
        interpolation=cv2.INTER_AREA)
    cases.append((
        "resolution_downsample_upscale",
        cv2.resize(low_resolution, (width, height),
                   interpolation=cv2.INTER_LINEAR),
        unchanged.copy(), 730,
    ))

    noise = rng.normal(0, 8, image.shape)
    noisy = np.clip(image.astype(np.float32) + noise, 0, 255).astype(np.uint8)
    cases.append(("sensor_noise", noisy, unchanged.copy(), 30))

    encoded_ok, encoded = cv2.imencode(
        ".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 35])
    if not encoded_ok:
        raise RuntimeError("OpenCV failed to encode the synthetic JPEG case.")
    compressed = cv2.imdecode(encoded, cv2.IMREAD_GRAYSCALE)
    if compressed is None:
        raise RuntimeError("OpenCV failed to decode the synthetic JPEG case.")
    cases.append(("jpeg_quality_35", compressed, unchanged.copy(), 30))

    changed = image.copy()
    truth = np.zeros_like(image)
    x1, y1 = width * 5 // 8, height * 5 // 8
    x2, y2 = min(width - 5, x1 + width // 6), min(height - 5, y1 + height // 6)
    cv2.rectangle(changed, (x1, y1), (x2, y2), 245, -1)
    truth[y1:y2 + 1, x1:x2 + 1] = 255
    cases.append(("known_synthetic_object_change", changed, truth, 365))
    return cases


def environmental_variation_matrix():
    """Measure pixel-level TP/FP/FN for deterministic synthetic cases.

    The detector receives images already in a common pixel frame; this
    isolates the change-mask stage from ORB/RANSAC registration.
    """
    image = _synthetic_scene()
    valid_mask = np.full_like(image, 255)
    rows = []
    for case, recent, truth, gap_days in _environmental_cases(image):
        result = detect_changes(image, recent, valid_mask)
        predicted = result["change_mask"] > 0
        expected = truth > 0
        tp = int(np.count_nonzero(predicted & expected))
        fp = int(np.count_nonzero(predicted & ~expected))
        fn = int(np.count_nonzero(~predicted & expected))
        precision = tp / (tp + fp) if tp + fp else None
        recall = tp / (tp + fn) if tp + fn else None
        f1 = (2 * precision * recall / (precision + recall)
              if precision is not None and recall is not None
              and precision + recall else None)
        rows.append({
            "case": case,
            "synthetic_capture_gap_days": gap_days,
            "truth_source": "generated target mask; not human annotation",
            "true_positive_pixels": tp,
            "false_positive_pixels": fp,
            "false_negative_pixels": fn,
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "predicted_change_pixels": int(np.count_nonzero(predicted)),
            "valid_pixels": int(result["valid_pixels"]),
            "change_percentage": result["change_percentage"],
            "threshold_used": result["threshold_used"],
        })
    return rows


def _peak_working_set_bytes():
    """Read process high-water memory using native OS APIs."""
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class ProcessMemoryCounters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
                ("PrivateUsage", ctypes.c_size_t),
            ]

        counters = ProcessMemoryCounters()
        counters.cb = ctypes.sizeof(counters)
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        psapi.GetProcessMemoryInfo.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(ProcessMemoryCounters),
            wintypes.DWORD,
        ]
        psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        process = kernel32.GetCurrentProcess()
        ok = psapi.GetProcessMemoryInfo(
            process, ctypes.byref(counters), counters.cb)
        if not ok:
            raise OSError(ctypes.get_last_error(),
                          "GetProcessMemoryInfo failed.")
        return int(counters.PeakWorkingSetSize)

    try:
        import resource
    except ImportError:
        return None
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return int(peak if sys.platform == "darwin" else peak * 1024)


def _encode_image(image, image_format, geotiff=False):
    if geotiff:
        import rasterio
        from rasterio.io import MemoryFile
        from rasterio.transform import from_origin

        height, width = image.shape[:2]
        with MemoryFile() as memory_file:
            with memory_file.open(
                driver="GTiff", width=width, height=height, count=3,
                dtype="uint8", crs="EPSG:32643",
                transform=from_origin(500000, 1600000, 0.5, 0.5),
            ) as dataset:
                dataset.write(np.moveaxis(image, 2, 0))
            return memory_file.read()
    ok, encoded = cv2.imencode(image_format, image)
    if not ok:
        raise RuntimeError("OpenCV failed to encode benchmark image.")
    return encoded.tobytes()


def _make_color_pair(width, height, image_format, geotiff=False):
    rng = np.random.default_rng(2026)
    old = rng.integers(30, 220, size=(height, width, 3), dtype=np.uint8)
    cv2.rectangle(old, (10, 10), (width // 3, height // 3),
                  (30, 180, 70), 4)
    cv2.line(old, (10, height - 20), (width - 20, height // 2),
             (230, 30, 160), 3)
    recent = old.copy()
    x1, y1 = width * 2 // 3, height * 2 // 3
    cv2.rectangle(recent, (x1, y1),
                  (min(width - 5, x1 + max(20, width // 12)),
                   min(height - 5, y1 + max(20, height // 12))),
                  (250, 250, 250), -1)
    return (
        _encode_image(old, image_format, geotiff),
        _encode_image(recent, image_format, geotiff),
    )


def _run_analysis_case(width, height, image_format, geotiff, repetitions):
    from modules.pipeline import run_analysis

    old_bytes, recent_bytes = _make_color_pair(
        width, height, image_format, geotiff)
    statuses = []
    seconds = []
    analysis_metrics = []
    with tempfile.TemporaryDirectory(dir=str(ROOT), prefix="geosage-bench-") as temp_root:
        for index in range(repetitions):
            case_dir = Path(temp_root) / ("parcel_%d" % index)
            started = time.perf_counter()
            result = run_analysis(old_bytes, recent_bytes, case_dir,
                                  "benchmark_%d" % index)
            seconds.append(time.perf_counter() - started)
            statuses.append(result.get("status"))
            analysis_metrics.append({
                "status": result.get("status"),
                "change_percentage": result.get("change", {}).get(
                    "change_percentage"),
                "changed_pixels": result.get("change", {}).get(
                    "changed_pixels"),
                "valid_pixels": result.get("change", {}).get("valid_pixels"),
                "regions": len(result.get("regions", [])),
                "registration": result.get("registration", {}),
            })
    return {
        "dimensions_px": [width, height],
        "input_format": "GeoTIFF" if geotiff else image_format.upper().lstrip("."),
        "synthetic_georeference": (
            "EPSG:32643 with 0.5 m pixel transform" if geotiff else None),
        "repetitions": repetitions,
        "statuses": statuses,
        "analysis_metrics": analysis_metrics,
        "elapsed_seconds_each": [round(value, 3) for value in seconds],
        "elapsed_seconds_total": round(sum(seconds), 3),
    }


def _benchmark_worker(case_name):
    cases = {
        "small": (320, 320, ".png", False, 1),
        "standard": (1600, 1200, ".jpg", False, 1),
        "highres_geotiff": (3200, 2400, ".tif", True, 1),
        "multiple_parcels": (1600, 1200, ".jpg", False, 2),
    }
    if case_name == "concurrent":
        width, height = 1600, 1200
        old_bytes, recent_bytes = _make_color_pair(width, height, ".jpg")
        from modules.pipeline import run_analysis

        def analyze(index):
            with tempfile.TemporaryDirectory(
                    dir=str(ROOT), prefix="geosage-concurrent-") as output:
                result = run_analysis(old_bytes, recent_bytes, output,
                                      "concurrent_%d" % index)
                return {
                    "status": result.get("status"),
                    "change_percentage": result.get("change", {}).get(
                        "change_percentage"),
                    "changed_pixels": result.get("change", {}).get(
                        "changed_pixels"),
                    "registration": result.get("registration", {}),
                }

        started = time.perf_counter()
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(analyze, (1, 2)))
        return {
            "case": case_name,
            "dimensions_px_each": [width, height],
            "concurrent_workers": 2,
            "outcomes": outcomes,
            "elapsed_seconds_total": round(time.perf_counter() - started, 3),
            "peak_working_set_bytes": _peak_working_set_bytes(),
            "memory_scope": "child-process peak working set, including inputs",
            "interpretation": "synthetic processing concurrency, not Flask user-load testing",
        }

    width, height, image_format, geotiff, repetitions = cases[case_name]
    result = _run_analysis_case(width, height, image_format, geotiff,
                                repetitions)
    result.update({
        "case": case_name,
        "peak_working_set_bytes": _peak_working_set_bytes(),
        "memory_scope": "child-process peak working set, including inputs",
        "interpretation": "synthetic input; not field or production performance",
    })
    return result


def run_scalability_benchmarks():
    """Run isolated synthetic size, parcel-count and concurrency cases."""
    reports = []
    for case in ("small", "standard", "highres_geotiff",
                 "multiple_parcels", "concurrent"):
        try:
            completed = subprocess.run(
                [sys.executable, "-m", "benchmarks.advanced_validation",
                 "--worker", case],
                cwd=str(ROOT), check=True, capture_output=True, text=True)
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(
                "Scalability worker '%s' failed: %s" %
                (case, exc.stderr.strip() or exc.stdout.strip())
            ) from exc
        report = json.loads(completed.stdout)
        outcomes = report.get("analysis_metrics", report.get("outcomes", []))
        statuses = [outcome.get("status") for outcome in outcomes]
        if not outcomes or any(status != "ok" for status in statuses):
            raise RuntimeError(
                "Scalability worker '%s' did not complete all analyses: %s" %
                (case, statuses)
            )
        reports.append(report)
    return reports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", choices=(
        "small", "standard", "highres_geotiff", "multiple_parcels",
        "concurrent"))
    parser.add_argument("--json", type=Path,
                        help="Write the combined validation report to this path.")
    args = parser.parse_args()
    if args.worker:
        print(json.dumps(_benchmark_worker(args.worker)))
        return
    report = {
        "synthetic_environment_variations": environmental_variation_matrix(),
        "scalability": run_scalability_benchmarks(),
        "limitations": [
            "Synthetic labels are generated masks, not human or survey annotations.",
            "The change-mask matrix assumes already aligned image pairs.",
            "GeoTIFF tags are included in the benchmark input, but the current image pipeline decodes pixel arrays and does not use CRS metadata.",
            "Threaded processing does not represent live Flask requests, database contention, or production user load.",
        ],
    }
    text = json.dumps(report, indent=2)
    if args.json:
        args.json.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
