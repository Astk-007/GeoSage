"""Reproducible advanced QA audit tests.

These tests cover gaps not represented by the baseline suite. They use
temporary in-memory database state and synthetic geometry/images. They do
not establish real-world GIS accuracy or field survey validity.
"""
import io
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np
import pytest
from PIL import Image
from shapely.geometry import Polygon
from sqlalchemy.exc import IntegrityError

from database.db import db
from database.models import (AnalysisResult, LandImage, LandParcel, User)
from modules.boundaries import (
    BoundaryError,
    compare_polygons,
    geojson_from_coords,
    parse_geojson,
    parse_kml,
)
from modules.change_detection import (
    ChangeDetectionError,
    detect_changes,
)
from modules.report import generate_report
from config import ProductionConfig


def png_bytes(width=64, height=64, color=(80, 120, 50)):
    output = io.BytesIO()
    Image.new("RGB", (width, height), color).save(output, format="PNG")
    return output.getvalue()


def login(client, email="analyst@geosage.test", password="Analyst@1234"):
    return client.post(
        "/login",
        data={"email": email, "password": password},
    )


def test_AA_AUTH_001_open_redirect_is_blocked(app):
    """AD-001: External redirect in next parameter must not be followed."""
    client = app.test_client()
    login(client)
    response = client.post(
        "/login?next=https://evil.example",
        data={"email": "analyst@geosage.test", "password": "Analyst@1234"},
        follow_redirects=False,
    )
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/dashboard")
    assert "evil.example" not in response.headers["Location"]


def test_AA_AUTH_002_anonymous_next_requires_login(app):
    """AD-002: Protected route next URL redirects to login, not external host."""
    client = app.test_client()
    response = client.get(
        "/parcels/1?next=https://evil.example",
        follow_redirects=False,
    )
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_AA_SEC_001_failed_login_attempts_are_not_throttled(app):
    """AD-002A: Repeated failed logins must trigger a demonstrable throttle."""
    client = app.test_client()
    responses = []
    for _ in range(12):
        response = client.post(
            "/login",
            data={
                "email": "analyst@geosage.test",
                "password": "DefinitelyWrong1",
            },
        )
        responses.append(response.status_code)
    assert responses[-1] == 429


def test_AA_SEC_002_production_session_cookie_flags_are_explicit():
    """AD-002B: Production cookie hardening attributes must be configured."""
    assert getattr(ProductionConfig, "SESSION_COOKIE_SECURE", False) is True
    assert getattr(ProductionConfig, "SESSION_COOKIE_HTTPONLY", False) is True
    assert getattr(ProductionConfig, "SESSION_COOKIE_SAMESITE", None) == "Lax"


def test_AA_AUTH_003_admin_toggle_runtime_bug(app):
    """AD-003: Administrator account activation/deactivation must not crash."""
    client = app.test_client()
    login(client, "admin@geosage.test", "Admin@1234")
    with app.app_context():
        person = db.session.query(User).filter_by(
            email="analyst@geosage.test"
        ).one()
        person_id = person.id

    response = client.post(
        f"/admin/users/{person_id}/toggle",
        follow_redirects=False,
    )
    assert response.status_code == 302
    with app.app_context():
        person = db.session.get(User, person_id)
        assert person.is_active is False


def test_AA_AUTH_004_admin_role_change_runtime_bug(app):
    """AD-004: Administrator role change must not crash."""
    client = app.test_client()
    login(client, "admin@geosage.test", "Admin@1234")
    with app.app_context():
        person = db.session.query(User).filter_by(
            email="analyst@geosage.test"
        ).one()
        person_id = person.id

    response = client.post(
        f"/admin/users/{person_id}/role",
        data={"role": "admin"},
        follow_redirects=False,
    )
    assert response.status_code == 302
    with app.app_context():
        person = db.session.get(User, person_id)
        assert person.role == "admin"


def test_AA_SURVEY_001_all_india_hierarchy_has_required_states(app):
    """AD-005: The all-India hierarchy exposes a broad state/UT catalog."""
    client = app.test_client()
    login(client)
    response = client.get("/api/surveys/options")
    assert response.status_code == 200
    states = set(response.get_json()["states"])
    representative = {
        "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar",
        "Goa", "Gujarat", "Haryana", "Karnataka", "Kerala",
        "Maharashtra", "Tamil Nadu", "Telangana", "Uttar Pradesh",
        "West Bengal", "Delhi", "Ladakh", "Lakshadweep",
    }
    missing = representative - states
    assert not missing, f"Missing representative state/UT entries: {sorted(missing)}"


def test_AA_SURVEY_002_unknown_cascade_entries_are_safe(app):
    """AD-006: Unknown state/district/taluk values return empty options."""
    client = app.test_client()
    login(client)
    response = client.get(
        "/api/surveys/options",
        query_string={
            "state": "<script>",
            "district": "../../unknown",
            "taluk": "!",
        },
    )
    assert response.status_code == 200
    data = response.get_json()
    assert data["districts"] == []
    assert data["taluks"] == []
    assert data["survey_numbers"] == []


@pytest.mark.parametrize(
    "raw",
    [
        '{"type":"FeatureCollection","features":[null]}',
        '{"type":"FeatureCollection","features":[{"geometry":null}]}',
        '{"type":"FeatureCollection","features":"not-a-list"}',
    ],
)
def test_AA_GIS_001_malformed_featurecollections_rejected(raw):
    """AD-007: Malformed FeatureCollection shapes must produce a clear error."""
    with pytest.raises((BoundaryError, AttributeError, TypeError)):
        parse_geojson(raw)


def test_AA_GIS_002_valid_kml_polygon_parses():
    """AD-008: A KML Polygon in the standard namespace is accepted."""
    kml = """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2"><Document><Placemark>
<Polygon><outerBoundaryIs><LinearRing><coordinates>
75.0,15.0,0 75.1,15.0,0 75.1,15.1,0 75.0,15.1,0 75.0,15.0,0
</coordinates></LinearRing></outerBoundaryIs></Polygon>
</Placemark></Document></kml>"""
    polygons, crs_name = parse_kml(kml)
    assert len(polygons) == 1
    assert polygons[0].is_valid
    assert crs_name.startswith("EPSG:4326")


def test_AA_GIS_003_malformed_kml_xml_rejected():
    """AD-009: Truncated KML XML must be rejected as invalid XML."""
    with pytest.raises(BoundaryError, match="Invalid KML/XML"):
        parse_kml("<kml><Document>")


def test_AA_GIS_004_self_intersecting_polygon_rejected():
    """AD-010: Bow-tie polygons are geometrically invalid."""
    with pytest.raises(BoundaryError, match="geometrically invalid"):
        geojson_from_coords(
            [(75, 15), (75.001, 15.001), (75, 15.001),
             (75.001, 15), (75, 15)],
            space="geographic",
        )


def test_AA_GIS_005_unclosed_small_polygon_is_closed_and_valid():
    """AD-011: A geographic polygon may omit the closing point."""
    polygon = geojson_from_coords(
        [(75, 15), (75.001, 15), (75.001, 15.001), (75, 15.001)],
        space="geographic",
    )
    assert polygon.is_valid
    assert polygon.exterior.coords[0] == polygon.exterior.coords[-1]


def test_AA_GIS_006_out_of_range_lonlat_rejected():
    """AD-012: Swapped or out-of-WGS84 coordinate pairs are rejected."""
    with pytest.raises(BoundaryError, match="outside the WGS84"):
        geojson_from_coords(
            [(181, 15), (181.1, 15), (181.1, 15.1), (181, 15)],
            space="geographic",
        )


def test_AA_GIS_007_identical_polygons_have_full_iou():
    """AD-013: Identical image-space polygons report IoU 1.0."""
    points = [(10, 10), (110, 10), (110, 110), (10, 110), (10, 10)]
    first = geojson_from_coords(points, space="image")
    second = geojson_from_coords(points, space="image")
    result = compare_polygons(first, second, space="image")
    assert result["iou"] == 1.0
    assert result["boundary_distance"] == 0.0


def test_AA_CV_001_identical_images_report_no_change():
    """AD-014: Identical synthetic images are a no-change baseline."""
    gray = np.full((128, 128), 120, dtype=np.uint8)
    mask = np.full_like(gray, 255)
    result = detect_changes(gray, gray.copy(), mask)
    assert result["change_percentage"] == 0.0
    assert result["changed_pixels"] == 0
    assert result["regions"] == []


def test_AA_CV_002_uniform_brightness_change_is_controlled():
    """AD-015: Uniform intensity shifts are processed rather than crashed."""
    old = np.full((128, 128), 80, dtype=np.uint8)
    recent = np.full((128, 128), 160, dtype=np.uint8)
    mask = np.full_like(old, 255)
    result = detect_changes(old, recent, mask)
    assert 0 <= result["change_percentage"] <= 100
    assert result["valid_pixels"] == 128 * 128


def test_AA_CV_003_known_object_change_has_changed_pixels():
    """AD-016: A synthetic rectangular object change produces changed pixels."""
    old = np.full((128, 128), 80, dtype=np.uint8)
    recent = old.copy()
    cv2.rectangle(recent, (40, 40), (88, 88), 220, -1)
    mask = np.full_like(old, 255)
    result = detect_changes(old, recent, mask)
    assert result["change_percentage"] > 0
    assert result["changed_pixels"] > 0
    assert len(result["regions"]) >= 1


def test_AA_CV_004_shape_mismatch_fails_explicitly():
    """AD-017: Registration mismatch must raise a domain error, not a crash."""
    old = np.zeros((100, 100), dtype=np.uint8)
    recent = np.zeros((90, 100), dtype=np.uint8)
    with pytest.raises(ChangeDetectionError, match="shapes differ"):
        detect_changes(old, recent, np.ones_like(old, dtype=np.uint8))


def test_AA_CV_005_zero_overlap_fails_explicitly():
    """AD-018: No-overlap masks must not produce an inflated denominator."""
    gray = np.zeros((64, 64), dtype=np.uint8)
    with pytest.raises(ChangeDetectionError, match="do not overlap"):
        detect_changes(gray, gray, np.zeros_like(gray, dtype=np.uint8))


def test_AA_UPLOAD_001_polyglot_mime_is_rejected(app):
    """AD-019: Text bytes renamed to PNG are rejected by image validation."""
    client = app.test_client()
    login(client)
    with app.app_context():
        parcel = db.session.query(LandParcel).first()
        if parcel is None:
            user = db.session.query(User).filter_by(
                email="analyst@geosage.test"
            ).one()
            parcel = LandParcel(owner=user, parcel_name="Upload Audit Parcel")
            db.session.add(parcel)
            db.session.commit()
        parcel_id = parcel.id

    response = client.post(
        f"/parcels/{parcel_id}/images",
        data={
            "image": (io.BytesIO(b"<html><body>not an image</body></html>"), "polyglot.png"),
            "image_type": "old",
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert b"could not be decoded" in response.data


def test_AA_PDF_001_malformed_metadata_still_generates_pdf(app):
    """AD-020: Report generation tolerates malformed JSON metadata."""
    client = app.test_client()
    login(client)
    with app.app_context():
        user = db.session.query(User).filter_by(
            email="analyst@geosage.test"
        ).one()
        parcel = LandParcel(owner=user, parcel_name="PDF Audit Parcel")
        old = LandImage(parcel=parcel, image_path="missing-old.png", image_type="old")
        recent = LandImage(parcel=parcel, image_path="missing-recent.png", image_type="recent")
        analysis = AnalysisResult(
            parcel=parcel,
            old_image=old,
            new_image=recent,
            change_percentage=None,
            processing_method="synthetic audit",
            processing_metadata="{bad json",
            artifacts="{bad json",
            boundary_summary="{bad json",
        )
        db.session.add_all([parcel, old, recent, analysis])
        db.session.commit()
        analysis_id = analysis.id

    response = client.get(f"/reports/{analysis_id}/download")
    assert response.status_code == 200
    assert response.content_type == "application/pdf"
    assert response.data.startswith(b"%PDF")
    assert len(response.data) > 1000


def test_AA_DB_001_duplicate_email_integrity(app):
    """AD-021: Duplicate e-mails remain blocked at database level."""
    with app.app_context():
        first = User(name="One", email="same@audit.test", role="analyst")
        first.set_password("AuditPass1")
        db.session.add(first)
        db.session.commit()
        second = User(name="Two", email="same@audit.test", role="analyst")
        second.set_password("AuditPass2")
        db.session.add(second)
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()


def test_AA_DB_002_cascade_delete_isolation(app):
    """AD-022: Deleting a parcel removes linked analyses and boundary records."""
    with app.app_context():
        user = db.session.query(User).filter_by(
            email="analyst@geosage.test"
        ).one()
        parcel = LandParcel(owner=user, parcel_name="Cascade Audit")
        old = LandImage(parcel=parcel, image_path="old.png", image_type="old")
        recent = LandImage(parcel=parcel, image_path="recent.png", image_type="recent")
        analysis = AnalysisResult(parcel=parcel, old_image=old, new_image=recent)
        db.session.add_all([parcel, old, recent, analysis])
        db.session.commit()
        parcel_id = parcel.id
        db.session.delete(parcel)
        db.session.commit()
        assert db.session.get(LandParcel, parcel_id) is None
        assert db.session.query(AnalysisResult).count() == 0
        assert db.session.query(LandImage).count() == 0


def test_AA_ERR_001_missing_report_analysis_returns_404(app):
    """AD-023: Missing analysis IDs are denied as 404 by the report route."""
    client = app.test_client()
    login(client)
    assert client.get("/reports/999999/download").status_code == 404


def test_AA_PERF_001_health_concurrent_request_smoke(app):
    """AD-024: 40 concurrent health requests complete within a smoke threshold."""
    barrier = threading.Barrier(20)

    def request_health():
        barrier.wait(timeout=5)
        client = app.test_client()
        started = time.perf_counter()
        response = client.get("/health")
        elapsed = time.perf_counter() - started
        return response.status_code, elapsed

    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=20) as pool:
        results = list(pool.map(lambda _: request_health(), range(40)))
    total = time.perf_counter() - started

    assert all(status == 200 for status, _ in results)
    assert max(elapsed for _, elapsed in results) < 5.0
    assert total < 10.0


# --- Tests for Phase 2: Advanced GIS and Boundary Intelligence ---


def test_AA_GIS_008_multipolygon_geojson_parses(app):
    """AD-008: GeoJSON MultiPolygon is parsed correctly."""
    geojson = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {
                    "type": "MultiPolygon",
                    "coordinates": [
                        [[[75, 15], [75.01, 15], [75.01, 15.01], [75, 15.01], [75, 15]]],
                        [[[75.02, 15.02], [75.03, 15.02], [75.03, 15.03], [75.02, 15.03], [75.02, 15.02]]]
                    ]
                },
                "properties": {}
            }
        ]
    }
    import json
    from modules.boundaries import parse_geojson
    
    polygons, crs_name = parse_geojson(json.dumps(geojson))
    assert len(polygons) == 2
    assert all(p.is_valid for p in polygons)
    assert crs_name == "EPSG:4326 (GeoJSON default)"


def test_AA_GIS_009_multipolygon_comparison(app):
    """AD-009: MultiPolygon comparison works correctly."""
    from modules.boundaries import compare_multipolygons, geojson_from_coords
    from shapely.geometry import Polygon
    
    poly1 = geojson_from_coords([(75, 15), (75.01, 15), (75.01, 15.01), (75, 15.01), (75, 15)], space="geographic")
    poly2 = geojson_from_coords([(75.001, 15.001), (75.011, 15.001), (75.011, 15.011), (75.001, 15.011), (75.001, 15.001)], space="geographic")
    
    result = compare_multipolygons([poly1], [poly2], space="geographic")
    assert "iou" in result
    assert 0 <= result["iou"] <= 1


def test_AA_GIS_010_kml_multigeometry_parses(app):
    """AD-010: KML MultiGeometry with multiple Polygons is parsed."""
    kml = """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2"><Document>
<Placemark><MultiGeometry>
<Polygon><outerBoundaryIs><LinearRing><coordinates>
75,15,0 75.01,15,0 75.01,15.01,0 75,15.01,0 75,15,0
</coordinates></LinearRing></outerBoundaryIs></Polygon>
<Polygon><outerBoundaryIs><LinearRing><coordinates>
75.02,15.02,0 75.03,15.02,0 75.03,15.03,0 75.02,15.03,0 75.02,15.02,0
</coordinates></LinearRing></outerBoundaryIs></Polygon>
</MultiGeometry></Placemark></Document></kml>"""
    
    from modules.boundaries import parse_kml
    polygons, crs_name = parse_kml(kml)
    assert len(polygons) == 2
    assert all(p.is_valid for p in polygons)
    assert crs_name == "EPSG:4326 (KML default)"


def test_change_detection_accepts_three_channel_masks():
    """A 3-channel valid mask is normalized instead of crashing OpenCV."""
    gray = np.full((128, 128), 120, dtype=np.uint8)
    recent = gray.copy()
    recent[40:88, 40:88] = 220
    mask = np.full((128, 128, 3), 255, dtype=np.uint8)

    result = detect_changes(gray, recent, mask)

    assert result["change_mask"].ndim == 2
    assert result["change_mask"].dtype == np.uint8
    assert result["valid_pixels"] == 128 * 128


def test_change_detection_rejects_conflicting_three_channel_mask():
    gray = np.full((64, 64), 100, dtype=np.uint8)
    mask = np.zeros((64, 64, 3), dtype=np.uint8)
    mask[:, :, 1] = 255

    with pytest.raises(ChangeDetectionError, match="conflicting channels"):
        detect_changes(gray, gray, mask)


def test_survey_parse_boundary_kml_and_area_routes(app):
    client = app.test_client()
    login(client)

    kml = b"""<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2"><Document><Placemark>
<Polygon><outerBoundaryIs><LinearRing><coordinates>
75.0,15.0,0 75.001,15.0,0 75.001,15.001,0 75.0,15.001,0 75.0,15.0,0
</coordinates></LinearRing></outerBoundaryIs></Polygon>
</Placemark></Document></kml>"""

    parsed = client.post(
        "/api/surveys/parse-boundary",
        data={"boundary_file": (io.BytesIO(kml), "boundary.kml")},
        content_type="multipart/form-data",
    )
    assert parsed.status_code == 200
    geometry = parsed.get_json()["geometry"]
    assert geometry["type"] == "Polygon"

    area = client.post(
        "/api/surveys/area",
        json={"geometry": geometry},
    )
    assert area.status_code == 200
    data = area.get_json()
    assert data["authoritative"] is True
    assert data["area_m2"] > 0
    assert data["projected_epsg"] == 32643


def test_survey_template_has_one_draw_state_and_local_leaflet_draw():
    from pathlib import Path

    template = Path("templates/analysis/survey_analysis.html").read_text(
        encoding="utf-8")
    assert template.count("let isDrawing =") == 1
    assert template.count("let isEditing =") == 1
    assert template.count("let isDeleting =") == 1
    assert template.count("const drawToolbar =") == 1
    assert "leaflet-draw@1.0.4" not in template
    assert "vendor/leaflet-draw/leaflet.draw.js" in template
