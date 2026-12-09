"""Regression coverage for repaired user workflows and stored measurements."""
import json
from datetime import datetime

from shapely.geometry import Polygon

from database.db import db
from database.models import (AnalysisResult, BoundaryRecord, LandImage,
                             LandParcel, ReviewRecord, User)
from modules.boundaries import compare_polygons
from modules.session import SessionManager
from modules.report import db_latest_review


def _login(client, email="analyst@geosage.test", password="Analyst@1234"):
    client.post("/login", data={"email": email, "password": password})
    return client


def _make_analysis(owner, name="Test Parcel", processing_metadata=None):
    parcel = LandParcel(owner=owner, parcel_name=name)
    db.session.add(parcel)
    db.session.flush()
    previous = LandImage(
        parcel=parcel, image_path="uploads/old_images/missing-old.png",
        image_type="old", image_metadata=json.dumps({
            "width": 320, "height": 240, "format": "PNG",
            "file_size_bytes": 2048,
        }),
    )
    recent = LandImage(
        parcel=parcel, image_path="uploads/recent_images/missing-recent.png",
        image_type="recent", image_metadata=json.dumps({
            "width": 320, "height": 240, "format": "PNG",
            "file_size_bytes": 2048,
        }),
    )
    db.session.add_all([previous, recent])
    db.session.flush()
    analysis = AnalysisResult(
        parcel=parcel, old_image_id=previous.id, new_image_id=recent.id,
        change_percentage=12.5, processing_method="test",
        processing_metadata=processing_metadata or json.dumps({
            "status": "ok",
            "processing_seconds": 1.25,
            "change": {
                "changed_pixels": 120,
                "valid_pixels": 960,
                "threshold_used": 28,
            },
        }),
    )
    db.session.add(analysis)
    db.session.flush()
    return parcel, analysis


def test_assistant_lists_owned_analyses_and_returns_api_errors(app):
    with app.app_context():
        analyst = db.session.query(User).filter_by(
            email="analyst@geosage.test").one()
        stranger = User(name="Other", email="other-regression@geosage.test",
                        role="analyst")
        stranger.set_password("OtherPass1")
        _, owned = _make_analysis(analyst, "Owned parcel")
        private_parcel, private = _make_analysis(stranger, "Private parcel")
        db.session.add(LandImage(
            parcel=private_parcel, image_path="uploads/old_images/private.png",
            image_type="old",
        ))
        db.session.add(stranger)
        db.session.commit()
        owned_id, private_id = owned.id, private.id
        private_parcel_id = private_parcel.id

    client = _login(app.test_client())
    page = client.get("/assistant/")
    assert page.status_code == 200
    assert f"#{owned_id}".encode() in page.data
    assert b"Private parcel" not in page.data
    assert client.post("/assistant/ask", data={
        "analysis_id": owned_id, "question": "What changes were detected?"
    }).status_code == 200
    assert client.post("/assistant/ask", data={
        "analysis_id": "", "question": "Summarize"
    }).status_code == 400
    assert client.post("/assistant/ask", data={
        "analysis_id": 999999, "question": "Summarize"
    }).status_code == 404
    assert client.post("/assistant/ask", data={
        "analysis_id": private_id, "question": "Summarize"
    }).status_code == 403
    assert client.get(
        f"/analysis/api/parcels/{private_parcel_id}/images"
    ).status_code == 403
    assert client.get("/analysis/api/parcels/999999/images").status_code == 404


def test_review_latest_status_and_dashboard_count_are_consistent(app):
    with app.app_context():
        analyst = db.session.query(User).filter_by(
            email="analyst@geosage.test").one()
        admin = db.session.query(User).filter_by(
            email="admin@geosage.test").one()
        _, first = _make_analysis(analyst, "Review parcel one")
        _, second = _make_analysis(analyst, "Review parcel two")
        db.session.add_all([
            ReviewRecord(analysis=first, reviewer=admin,
                         review_status=ReviewRecord.STATUS_PENDING),
            ReviewRecord(analysis=first, reviewer=admin,
                         review_status=ReviewRecord.STATUS_VERIFIED),
            ReviewRecord(analysis=second, reviewer=admin,
                         review_status=ReviewRecord.STATUS_REJECTED),
        ])
        db.session.commit()
        first_id = first.id

    admin_client = _login(
        app.test_client(), "admin@geosage.test", "Admin@1234")
    queue = admin_client.get("/reviews/")
    assert f"/analysis/{first_id}".encode() in queue.data
    assert b"Verified by Reviewer" in queue.data
    dashboard = admin_client.get("/dashboard")
    assert b'<div class="value">0</div><div class="label">Pending Verification' in dashboard.data
    assert admin_client.get("/api/dashboard/charts").get_json()[
        "pending_verification"] == 0

    response = admin_client.post(
        f"/reviews/{first_id}/record",
        data={"status": ReviewRecord.STATUS_PENDING, "comments": "Recheck"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    with app.app_context():
        latest = (db.session.query(ReviewRecord)
                  .filter_by(analysis_id=first_id)
                  .order_by(ReviewRecord.id.desc()).first())
        assert latest.review_status == ReviewRecord.STATUS_PENDING
        assert latest.reviewer.email == "admin@geosage.test"
        assert latest.reviewed_at is not None
    assert admin_client.get("/api/dashboard/charts").get_json()[
        "pending_verification"] == 1
    dashboard = admin_client.get("/dashboard")
    assert b'<div class="value">1</div><div class="label">Pending Verification' in dashboard.data

    analyst_client = _login(app.test_client())
    denied = analyst_client.post(
        f"/reviews/{first_id}/record",
        data={"status": ReviewRecord.STATUS_REJECTED},
        follow_redirects=True,
    )
    assert denied.status_code == 200
    with app.app_context():
        latest = (db.session.query(ReviewRecord)
                  .filter_by(analysis_id=first_id)
                  .order_by(ReviewRecord.id.desc()).first())
        assert latest.review_status == ReviewRecord.STATUS_PENDING
    assert b"Only administrators can record verification decisions" in denied.data


def test_saved_image_api_and_invalid_selection_ids(app):
    with app.app_context():
        analyst = db.session.query(User).filter_by(
            email="analyst@geosage.test").one()
        parcel = LandParcel(owner=analyst, parcel_name="Images parcel")
        db.session.add(parcel)
        db.session.flush()
        image = LandImage(
            parcel=parcel, image_path="uploads/old_images/test.png",
            image_type="old", image_metadata='{"width": 200, "height": 150}',
        )
        db.session.add(image)
        db.session.commit()
        parcel_id, image_id = parcel.id, image.id

    client = _login(app.test_client())
    response = client.get(f"/analysis/api/parcels/{parcel_id}/images")
    assert response.status_code == 200
    assert response.get_json()["images"][0]["id"] == image_id
    assert client.get(f"/analysis/new?parcel_id={parcel_id}").status_code == 200
    invalid = client.post("/analysis/new", data={
        "parcel_id": parcel_id, "old_image_id": "not-an-id",
    })
    assert invalid.status_code == 400


def test_boundary_map_uses_saved_geographic_geometry(app):
    coordinates = [
        [75.0, 15.0], [75.001, 15.0], [75.001, 15.001],
        [75.0, 15.001], [75.0, 15.0],
    ]
    with app.app_context():
        analyst = db.session.query(User).filter_by(
            email="analyst@geosage.test").one()
        parcel = LandParcel(owner=analyst, parcel_name="Mapped parcel",
                            latitude=15.0, longitude=75.0)
        db.session.add(parcel)
        db.session.flush()
        boundary = BoundaryRecord(
            parcel=parcel, geometry_type="Polygon", space="geographic",
            source="upload", label="Recorded outline",
            geometry_json=json.dumps(coordinates),
        )
        db.session.add(boundary)
        db.session.commit()
        parcel_id, boundary_id = parcel.id, boundary.id

    client = _login(app.test_client())
    mapped = client.get("/api/map/parcels").get_json()
    assert len(mapped["features"]) == 2
    polygon = next(feature for feature in mapped["features"]
                   if feature["geometry"]["type"] == "Polygon")
    assert polygon["geometry"]["coordinates"][0] == coordinates
    detail = client.get(f"/boundaries/parcel/{parcel_id}")
    assert detail.status_code == 200
    assert b"Geographic Boundary Outlines" in detail.data
    assert client.get(
        f"/boundaries/record/{boundary_id}/geojson"
    ).get_json()["geometry"]["type"] == "Polygon"


def test_processing_metrics_render_and_pdf_download(app):
    with app.app_context():
        analyst = db.session.query(User).filter_by(
            email="analyst@geosage.test").one()
        _, analysis = _make_analysis(analyst, "Report parcel")
        analysis.boundary_summary = json.dumps({
            "iou": 0.8, "overlap_in_recorded": 0.9,
            "overlap_in_candidate": 0.88, "outside_share": 0.1,
            "missing_share": 0.12, "displacement": 4.2, "unit": "m",
            "area_a_m2": 120.0, "area_b_m2": 115.0,
            "area_difference_m2": 5.0, "projected_epsg": 32643,
            "priority": "low", "note": "Potential discrepancy only.",
        })
        db.session.commit()
        analysis_id = analysis.id

    client = _login(app.test_client())
    detail = client.get(f"/analysis/{analysis_id}")
    assert detail.status_code == 200
    assert b"Changed Pixels" in detail.data
    assert b"120 of 960" in detail.data
    assert b"Threshold Used" in detail.data
    assert b"Area difference" in detail.data
    report = client.get(f"/reports/{analysis_id}/download")
    assert report.status_code == 200
    assert report.mimetype == "application/pdf"
    assert report.data.startswith(b"%PDF")


def test_geographic_boundary_metrics_use_projected_units():
    recorded = Polygon([
        (75.0, 15.0), (75.001, 15.0), (75.001, 15.001),
        (75.0, 15.001), (75.0, 15.0),
    ])
    candidate = Polygon([
        (75.0001, 15.0), (75.0011, 15.0), (75.0011, 15.001),
        (75.0001, 15.001), (75.0001, 15.0),
    ])
    result = compare_polygons(recorded, candidate)
    assert result["projected_epsg"] == 32643
    assert result["area_unit"] == "m²"
    assert result["distance_unit"] == "m"
    assert result["area_a_m2"] > 0
    assert result["area_difference_m2"] != 0
    assert 0 < result["iou"] < 1


def test_same_timestamp_latest_review_is_shared_by_dashboard_history_and_pdf(
        app, monkeypatch):
    with app.app_context():
        analyst = db.session.query(User).filter_by(
            email="analyst@geosage.test").one()
        admin = db.session.query(User).filter_by(
            email="admin@geosage.test").one()
        parcel, analysis = _make_analysis(analyst, "Timestamp tie parcel")
        timestamp = datetime(2026, 5, 1, 12, 0, 0)
        older = ReviewRecord(
            analysis=analysis, reviewer=admin,
            review_status=ReviewRecord.STATUS_PENDING, reviewed_at=timestamp,
        )
        newer = ReviewRecord(
            analysis=analysis, reviewer=admin,
            review_status=ReviewRecord.STATUS_VERIFIED, reviewed_at=timestamp,
        )
        db.session.add_all([older, newer])
        db.session.commit()
        analysis_id, parcel_id = analysis.id, parcel.id
        expected_review_id = newer.id
        assert older.id < newer.id
        assert db_latest_review(analysis).id == expected_review_id

    client = _login(app.test_client(), "admin@geosage.test", "Admin@1234")
    dashboard = client.get("/dashboard")
    assert dashboard.status_code == 200
    assert b'<div class="value">0</div><div class="label">Pending Verification' in dashboard.data
    queue = client.get("/reviews/")
    assert b"Verified by Reviewer" in queue.data
    history = client.get(f"/history/?parcel={parcel_id}")
    assert b"verified_by_reviewer" in history.data

    from modules import report
    selected = []
    original_lookup = report.db_latest_review

    def record_pdf_review(analysis):
        review = original_lookup(analysis)
        selected.append(review.id)
        return review

    monkeypatch.setattr(report, "db_latest_review", record_pdf_review)
    pdf_response = client.get(f"/reports/{analysis_id}/download")
    assert pdf_response.status_code == 200
    assert pdf_response.data.startswith(b"%PDF")
    assert selected == [expected_review_id]


def test_session_manager_import_and_login_logout_functionality(app):
    manager = SessionManager(app)
    with app.app_context():
        registered = manager.register_user({
            "name": "Session Tester",
            "email": "session-tester@geosage.test",
            "password": "SessionPass1",
            "confirm": "SessionPass1",
        })
        assert registered.email == "session-tester@geosage.test"

    with app.test_request_context("/"):
        assert manager.get_current_user() is None
        assert manager.login_user(" SESSION-TESTER@GEOSAGE.TEST ", "SessionPass1")
        assert manager.get_current_user().email == "session-tester@geosage.test"
        manager.logout_user()
        assert manager.get_current_user() is None
