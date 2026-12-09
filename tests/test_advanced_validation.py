"""Controlled environmental and geospatial validation regressions."""
from pyproj import Geod, Transformer
from shapely.geometry import Polygon

from benchmarks.advanced_validation import environmental_variation_matrix
from modules.boundaries import compare_polygons, projected_metrics


def test_synthetic_environmental_matrix_reports_false_and_missed_pixels():
    rows = environmental_variation_matrix()
    cases = {row["case"]: row for row in rows}

    assert {
        "identical", "uniform_lighting", "cloud_coverage_25",
        "cloud_coverage_55", "shadow", "seasonal_vegetation",
        "resolution_downsample_upscale", "sensor_noise", "jpeg_quality_35",
        "known_synthetic_object_change",
    } <= set(cases)
    assert cases["identical"]["false_positive_pixels"] == 0
    assert cases["known_synthetic_object_change"]["true_positive_pixels"] > 0
    assert cases["known_synthetic_object_change"]["false_negative_pixels"] >= 0
    assert all(row["truth_source"] ==
               "generated target mask; not human annotation" for row in rows)
    for row in rows:
        assert row["valid_pixels"] == 384 * 384
        assert row["false_positive_pixels"] >= 0
        assert row["false_negative_pixels"] >= 0


def test_utm_control_coordinate_and_round_trip():
    forward = Transformer.from_crs(
        "EPSG:4326", "EPSG:32643", always_xy=True)
    inverse = Transformer.from_crs(
        "EPSG:32643", "EPSG:4326", always_xy=True)

    easting, northing = forward.transform(75.0, 15.0)
    assert abs(easting - 500000.0) < 0.02
    assert abs(northing - 1658325.9936) < 0.02

    longitude, latitude = inverse.transform(easting, northing)
    assert abs(longitude - 75.0) < 1e-8
    assert abs(latitude - 15.0) < 1e-8


def test_projected_area_and_boundary_displacement_are_separate_metrics():
    recorded = Polygon([
        (75.0, 15.0), (75.001, 15.0), (75.001, 15.001),
        (75.0, 15.001), (75.0, 15.0),
    ])
    east_shifted = Polygon([
        (75.0001, 15.0), (75.0011, 15.0), (75.0011, 15.001),
        (75.0001, 15.001), (75.0001, 15.0),
    ])
    area_m2, _, epsg = projected_metrics(recorded)
    geodesic_area_m2 = abs(
        Geod(ellps="WGS84").geometry_area_perimeter(recorded)[0])
    comparison = compare_polygons(recorded, east_shifted)
    expected_displacement_m = Geod(ellps="WGS84").inv(
        75.0, 15.0, 75.0001, 15.0)[2]

    assert epsg == comparison["projected_epsg"] == 32643
    assert abs(area_m2 - geodesic_area_m2) / geodesic_area_m2 < 0.002
    assert comparison["boundary_distance"] > 0
    assert abs(comparison["boundary_distance"] -
               expected_displacement_m) < 0.05
    assert abs(comparison["area_difference_m2"]) < 1.0
    assert comparison["distance_unit"] == "m"
    assert comparison["area_unit"] == "m²"
