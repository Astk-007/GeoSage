"""Survey lookup and unified change-analysis workflow tests."""
import io
import json

from PIL import Image

from database.db import db
from database.models import (AnalysisResult, BoundaryRecord, LandImage,
                             LandParcel)


def make_png(width=120, height=100, color=(30, 100, 70)):
    output = io.BytesIO()
    Image.new("RGB", (width, height), color).save(output, format="PNG")
    return output.getvalue()


def login(client):
    client.post(
        "/login",
        data={"email": "analyst@geosage.test", "password": "Analyst@1234"},
    )


def test_survey_page_and_cascading_lookup(app):
    client = app.test_client()
    login(client)

    page = client.get("/analysis/survey")
    assert page.status_code == 200
    assert b"Run Change & Boundary Analysis" in page.data

    # Test state -> district -> taluk -> village -> survey_number cascade
    options = client.get(
        "/api/surveys/options",
        query_string={"state": "Karnataka"},
    )
    assert options.status_code == 200
    data = options.get_json()
    assert "states" in data
    assert "Karnataka" in data["states"]
    # When state is provided, districts for that state should be returned
    assert "Bagalkot" in data["districts"]
    assert "Bengaluru Rural" in data["districts"]
    assert data["taluks"] == []
    assert data["survey_numbers"] == []

    options = client.get(
        "/api/surveys/options",
        query_string={"state": "Karnataka", "district": "Mandya"},
    )
    assert options.status_code == 200
    data = options.get_json()
    assert "Mandya" in data["districts"]
    # When district is provided, taluks for that district should be returned
    assert "Mandya" in data["taluks"]
    assert "Maddur" in data["taluks"]
    assert data["survey_numbers"] == []

    options = client.get(
        "/api/surveys/options",
        query_string={"state": "Karnataka", "district": "Mandya", "taluk": "Mandya"},
    )
    assert options.status_code == 200
    data = options.get_json()
    assert "Mandya" in data["taluks"]
    # When taluk is provided (without village), preloaded survey numbers for that taluk are returned
    assert data["survey_numbers"] == ["58"]
    assert data["preloaded_available"] is True

    options = client.get(
        "/api/surveys/options",
        query_string={"state": "Karnataka", "district": "Mandya", "taluk": "Mandya", "village": "Doddamulagudu"},
    )
    assert options.status_code == 200
    data = options.get_json()
    assert data["survey_numbers"] == ["58"]
    assert data["preloaded_available"] is True

    lookup = client.get(
        "/api/surveys/lookup",
        query_string={
            "district": "Mandya",
            "taluk": "Mandya",
            "village": "Doddamulagudu",
            "survey_number": "58",
        },
    )
    assert lookup.status_code == 200
    feature = lookup.get_json()["feature"]
    assert feature["properties"]["owner_name"] == "Mahadeva Swamy"
    assert feature["geometry"]["type"] == "Polygon"


def test_survey_create_and_analyze(app, monkeypatch):
    client = app.test_client()
    login(client)

    calls = []

    def fake_run_analysis(old_bytes, new_bytes, output_dir, analysis_id,
                          **kwargs):
        calls.append((old_bytes, new_bytes, analysis_id))
        return {
            "status": "ok",
            "registration": {"method": "test"},
            "quality": {"old": 1.0, "new": 1.0},
            "change": {
                "change_percentage": 3.25,
                "changed_pixels": 325,
                "valid_pixels": 10000,
                "threshold_used": 25,
                "note": None,
            },
            "regions": [],
            "landuse": {
                "old": {},
                "new": {},
                "transitions": [],
                "method": "test",
            },
            "priority": {"label": "low", "breakdown": {}},
            "artifacts": {},
            "processing_seconds": 0.1,
        }

    monkeypatch.setattr("routes.analysis.run_analysis", fake_run_analysis)

    response = client.post(
        "/api/surveys/create-and-analyze",
        data={
            "state": "Karnataka",
            "district": "Mandya",
            "taluk": "Mandya",
            "village": "Doddamulagudu",
            "survey_number": "58",
            "old_image": (io.BytesIO(make_png()), "baseline.png"),
            "new_image": (io.BytesIO(make_png(color=(90, 140, 50))),
                          "current.png"),
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 302
    assert len(calls) == 1

    with app.app_context():
        parcel = db.session.query(LandParcel).filter_by(
            parcel_name="Survey 58 - Doddamulagudu").one()
        boundary = db.session.query(BoundaryRecord).filter_by(
            parcel_id=parcel.id).one()
        images = db.session.query(LandImage).filter_by(
            parcel_id=parcel.id).all()
        analysis = db.session.query(AnalysisResult).filter_by(
            parcel_id=parcel.id).one()

        assert parcel.location == "Mandya, Mandya, Doddamulagudu"
        assert boundary.source == "survey"
        assert boundary.geometry_type == "Polygon"
        assert boundary.geometry_json
        assert sorted(image.image_type for image in images) == ["old", "recent"]
        assert analysis.change_percentage == 3.25


def test_survey_lookup_requires_login(app):
    client = app.test_client()
    response = client.get("/api/surveys/options")
    assert response.status_code == 302


def test_survey_create_rejects_invalid_image(app):
    client = app.test_client()
    login(client)

    response = client.post(
        "/api/surveys/create-and-analyze",
        data={
            "state": "Karnataka",
            "district": "Mandya",
            "taluk": "Mandya",
            "village": "Doddamulagudu",
            "survey_number": "58",
            "old_image": (io.BytesIO(b"not an image"), "fake.png"),
            "new_image": (io.BytesIO(make_png()), "current.png"),
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 302
    with app.app_context():
        assert db.session.query(LandParcel).count() == 0


def test_survey_create_custom_with_boundary(app, monkeypatch):
    """Test creating a custom survey with a drawn boundary (non-Karnataka state)."""
    client = app.test_client()
    login(client)

    calls = []

    def fake_run_analysis(old_bytes, new_bytes, output_dir, analysis_id,
                          **kwargs):
        calls.append((old_bytes, new_bytes, analysis_id))
        return {
            "status": "ok",
            "registration": {"method": "test"},
            "quality": {"old": 1.0, "new": 1.0},
            "change": {
                "change_percentage": 5.5,
                "changed_pixels": 550,
                "valid_pixels": 10000,
                "threshold_used": 25,
                "note": None,
            },
            "regions": [],
            "landuse": {"old": {}, "new": {}, "transitions": [], "method": "test"},
            "priority": {"label": "low", "breakdown": {}},
            "artifacts": {},
            "processing_seconds": 0.1,
        }

    monkeypatch.setattr("routes.analysis.run_analysis", fake_run_analysis)

    # Simple polygon GeoJSON (a square around a point in Maharashtra)
    boundary_geojson = {
        "type": "Feature",
        "geometry": {
            "type": "Polygon",
            "coordinates": [[
                [73.85, 18.52],
                [73.86, 18.52],
                [73.86, 18.53],
                [73.85, 18.53],
                [73.85, 18.52]
            ]]
        },
        "properties": {}
    }

    response = client.post(
        "/api/surveys/create-and-analyze",
        data={
            "state": "Maharashtra",
            "district": "Pune",
            "taluk": "Haveli",
            "village": "Wagholi",
            "survey_number": "999",
            "hissa_number": "1",
            "owner_name": "Test Owner",
            "boundary_geojson": json.dumps(boundary_geojson),
            "old_image": (io.BytesIO(make_png()), "baseline.png"),
            "new_image": (io.BytesIO(make_png(color=(90, 140, 50))), "current.png"),
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 302
    assert len(calls) == 1

    with app.app_context():
        parcel = db.session.query(LandParcel).filter_by(
            parcel_name="Survey 999 - Wagholi").one()
        boundary = db.session.query(BoundaryRecord).filter_by(
            parcel_id=parcel.id).one()
        images = db.session.query(LandImage).filter_by(
            parcel_id=parcel.id).all()
        analysis = db.session.query(AnalysisResult).filter_by(
            parcel_id=parcel.id).one()

        assert parcel.location == "Pune, Haveli, Wagholi"
        assert boundary.source == "survey"
        assert boundary.geometry_type == "Polygon"
        assert boundary.geometry_json
        # Verify the boundary coordinates were saved
        import json as json_std
        saved_coords = json_std.loads(boundary.geometry_json)
        assert len(saved_coords) == 5  # closed ring
        assert sorted(image.image_type for image in images) == ["old", "recent"]
        assert analysis.change_percentage == 5.5


def test_survey_create_rejects_missing_boundary(app):
    """Test that custom survey without boundary is rejected."""
    client = app.test_client()
    login(client)

    response = client.post(
        "/api/surveys/create-and-analyze",
        data={
            "state": "Maharashtra",
            "district": "Pune",
            "taluk": "Haveli",
            "village": "Wagholi",
            "survey_number": "999",
            "old_image": (io.BytesIO(make_png()), "baseline.png"),
            "new_image": (io.BytesIO(make_png()), "current.png"),
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 302  # redirects back with flash
    with app.app_context():
        assert db.session.query(LandParcel).count() == 0


def test_survey_options_non_karnataka_no_preloaded(app):
    """Test that non-Karnataka states don't show preloaded surveys."""
    client = app.test_client()
    login(client)

    options = client.get(
        "/api/surveys/options",
        query_string={"state": "Maharashtra", "district": "Pune", "taluk": "Haveli", "village": "Wagholi"},
    )
    assert options.status_code == 200
    data = options.get_json()
    assert data["survey_numbers"] == []
    assert data["preloaded_available"] is False
