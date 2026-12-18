"""
GeoSage - End-to-end analysis pipeline (Stage 3 + Stage 5 integration).

Runs one comparison from stored image paths to persisted-ready result
data. This module owns the PROCESSING; Flask routes own persistence and
responses, keeping the algorithms independent of the web layer.

Steps:
  1. load + validate both images (with GeoTIFF metadata extraction)
  2. downscale for analysis speed
  3. quality assessment (feeds explanations and priority)
  4. CRS-aware alignment (geographic transform or ORB+RANSAC fallback)
  5. visual change detection over the valid overlap
  6. artifact generation (diff, mask, heatmap, overlay, side-by-side,
     registered view)
  7. land-use baseline observations for both images
  8. region explanations and per-region review priorities
  9. overall review priority via the transparent engine
"""
import time
from pathlib import Path

import cv2
import numpy as np

from modules import visuals
from modules.change_detection import ChangeDetectionError, detect_changes
from modules.explain import explain_region, explain_registration_failure
from modules.landuse import classify_landuse, compare_landuse
from modules.preprocessing import (ImageError, assess_quality, downscale,
                                    to_grayscale, validate_dimensions,
                                    load_image_bytes_with_metadata,
                                    align_images_geographically,
                                    calculate_geographic_area_pixels,
                                    get_image_metadata_for_storage)
from modules.priority import compute_priority
from modules.registration import register_images


def _write_artifact(folder, analysis_id, key, png_bytes, storage=None):
    filename = f"analysis_{analysis_id}_{key}.png"
    if storage is not None:
        from config import BASE_DIR
        storage_key = (Path(folder).resolve().relative_to(BASE_DIR) / filename).as_posix()
        return storage.save_bytes(storage_key, png_bytes, "image/png")
    path = Path(folder) / filename
    path.write_bytes(png_bytes)
    return path


def run_analysis(old_path, new_path, output_dir, analysis_id,
                 previous_changes=None, boundary_iou=None, storage=None):
    """Run the complete comparison pipeline.

    `old_path`/`new_path` are absolute paths of the previous and recent
    images; `output_dir` receives the generated artifacts. Returns a
    plain dict - the caller decides persistence.

    `previous_changes`  list of earlier change percentages (history nudge)
    `boundary_iou`      latest recorded-vs-candidate IoU for the parcel
    """
    started = time.time()
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Load images with GeoTIFF metadata extraction
    old_bytes = (bytes(old_path) if isinstance(old_path, (bytes, bytearray, memoryview))
                 else Path(old_path).read_bytes())
    new_bytes = (bytes(new_path) if isinstance(new_path, (bytes, bytearray, memoryview))
                 else Path(new_path).read_bytes())

    old_bgr, old_metadata = load_image_bytes_with_metadata(old_bytes)
    new_bgr, new_metadata = load_image_bytes_with_metadata(new_bytes)

    validate_dimensions(old_bgr)
    validate_dimensions(new_bgr)

    # Downscale for analysis speed (keep metadata for geographic calculations)
    old_small = downscale(old_bgr, 1600)
    new_small = downscale(new_bgr, 1600)
    del old_bgr, new_bgr

    old_gray = to_grayscale(old_small)
    new_gray = to_grayscale(new_small)

    quality_old = assess_quality(old_gray)
    quality_new = assess_quality(new_gray)

    # Try geographic alignment first, fall back to ORB/RANSAC
    aligned_old, aligned_new, alignment_method, common_metadata = align_images_geographically(
        old_small, old_metadata, new_small, new_metadata
    )

    # If geographic alignment didn't produce a match, use ORB/RANSAC
    if alignment_method.startswith("ORB+RANSAC"):
        registration = register_images(old_gray, new_gray)
        if not registration["success"]:
            return {
                "status": "registration_failed",
                "registration": registration["stats"],
                "explanation": explain_registration_failure(
                    registration["reason"], registration["stats"].get("failure_stage")),
                "quality": {"old": quality_old, "new": quality_new},
                "alignment_method": alignment_method,
                "processing_seconds": round(time.time() - started, 2),
                "artifacts": {},
            }
        # Use ORB/RANSAC registered images
        aligned_old = old_small
        aligned_new = registration["registered"]
        overlap_mask = registration["overlap_mask"]
    else:
        # Geographic alignment succeeded - create synthetic registration stats
        # and compute overlap mask from the aligned images
        registration = {
            "success": True,
            "stats": {
                "keypoints_old": 0,
                "keypoints_new": 0,
                "good_matches": 0,
                "inliers": 0,
                "inlier_ratio": 1.0,
                "median_reprojection_error": 0.0,
                "method": alignment_method,
            }
        }
        # Create a single-channel overlap mask. Keeping this 2-D is required
        # by OpenCV thresholding and connected-component extraction.
        overlap_mask = np.ones(old_gray.shape, dtype=np.uint8) * 255

    aligned_gray = to_grayscale(aligned_new) if aligned_new.ndim == 3 else aligned_new

    try:
        change = detect_changes(old_gray, aligned_gray, overlap_mask)
    except ChangeDetectionError as exc:
        return {
            "status": "comparison_failed",
            "reason": str(exc),
            "registration": registration["stats"] if "registration" in locals() else {},
            "quality": {"old": quality_old, "new": quality_new},
            "alignment_method": alignment_method,
            "processing_seconds": round(time.time() - started, 2),
            "artifacts": {},
        }


    # --- Artifacts -----------------------------------------------------------
    artifacts = {
        "difference": _write_artifact(output_dir, analysis_id, "difference",
                                      visuals.difference_visual(change["difference_image"]),
                                      storage),
        "mask": _write_artifact(output_dir, analysis_id, "mask",
                                visuals.change_mask_png(change["change_mask"]), storage),
        "heatmap": _write_artifact(output_dir, analysis_id, "heatmap",
                                   visuals.heatmap(change["difference_image"],
                                                   overlap_mask,
                                                   base_image=old_small), storage),
        "overlay": _write_artifact(output_dir, analysis_id, "overlay",
                                   visuals.contour_overlay(old_small, change["change_mask"]),
                                   storage),
        "registered": _write_artifact(output_dir, analysis_id, "registered",
                                      visuals.registered_overlay(old_small,
                                                                 cv2.cvtColor(aligned_gray, cv2.COLOR_GRAY2BGR) if aligned_gray.ndim == 2 else aligned_new),
                                      storage),
        "side_by_side": _write_artifact(output_dir, analysis_id, "side_by_side",
                                        visuals.side_by_side(old_small, cv2.cvtColor(
                                            aligned_gray, cv2.COLOR_GRAY2BGR) if aligned_gray.ndim == 2 else aligned_new), storage),
    }
    artifacts_rel = {
        key: (value if storage is not None else _as_relative(value))
        for key, value in artifacts.items()
    }

    # --- Land-use observations (Stage 5) --------------------------------------
    landuse_old = classify_landuse(old_small)
    landuse_new = classify_landuse(new_small)
    landuse_transitions = compare_landuse(landuse_old, landuse_new)
    landuse_segmentation = {
        "old": landuse_old["segmentation_png"],
        "new": landuse_new["segmentation_png"],
    }

    # --- Per-region records + explanations ------------------------------------
    valid_pixels = change["valid_pixels"]
    region_records = []
    for index, region in enumerate(change["regions"], start=1):
        region["priority"] = visuals.region_priority(
            region["pixel_area"], region["mean_intensity"], valid_pixels)
        region["detection_method"] = "difference thresholding + morphology"

        # Add geographic area if metadata available
        geographic_area = None
        if common_metadata and common_metadata.is_georeferenced:
            geographic_area = calculate_geographic_area_pixels(
                region["pixel_area"], common_metadata)

        explanation = explain_region(region, index, change["change_percentage"],
                                     registration["stats"])
        region_records.append({**region, "explanation": explanation,
                               "geographic_area_m2": geographic_area})

    priority_label, priority_breakdown = compute_priority(
        change_percentage=change["change_percentage"],
        boundary_iou=boundary_iou,
        image_quality={"quality_a": quality_old, "quality_b": quality_new},
        registration=registration["stats"] if "registration" in locals() else {},
        previous_changes=previous_changes,
    )

    if change["flag_suspicious"]:
        change_note = (
            "WARNING: the measured change covers almost the whole overlap - "
            "this usually means registration or illumination problems, not a "
            "real land change. Treat the result as unreliable."
        )
    else:
        change_note = None

    return {
        "status": "ok",
        "registration": registration["stats"] if "registration" in locals() else {},
        "quality": {"old": quality_old, "new": quality_new},
        "change": {
            "change_percentage": change["change_percentage"],
            "changed_pixels": change["changed_pixels"],
            "valid_pixels": change["valid_pixels"],
            "threshold_used": change["threshold_used"],
            "note": change_note,
        },
        "regions": region_records,
        "landuse": {
            "old": landuse_old["proportions"],
            "new": landuse_new["proportions"],
            "transitions": landuse_transitions,
            "method": landuse_old["method"],
            "segmentation": landuse_segmentation,
        },
        "priority": {"label": priority_label, "breakdown": priority_breakdown},
        "artifacts": artifacts_rel,
        "alignment_method": alignment_method,
        "old_image_metadata": get_image_metadata_for_storage(old_small, old_metadata),
        "new_image_metadata": get_image_metadata_for_storage(new_small, new_metadata),
        "processing_seconds": round(time.time() - started, 2),
    }


def _as_relative(path):
    from config import BASE_DIR
    return Path(path).resolve().relative_to(BASE_DIR).as_posix()
