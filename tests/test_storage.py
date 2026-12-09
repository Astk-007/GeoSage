"""Storage backend and end-to-end S3-compatible workflow coverage."""
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image
from botocore.exceptions import ClientError

from database.db import db
from database.models import AnalysisResult, LandParcel, User
from modules.storage import LocalStorage, S3Storage, StorageError, get_storage_backend


class MockS3Client:
    def __init__(self):
        self.objects = {}

    def put_object(self, Bucket, Key, Body, ContentType):
        self.objects[(Bucket, Key)] = bytes(Body)

    def get_object(self, Bucket, Key):
        return {"Body": io.BytesIO(self.objects[(Bucket, Key)])}

    def head_object(self, Bucket, Key):
        if (Bucket, Key) not in self.objects:
            raise ClientError(
                {"Error": {"Code": "404"},
                 "ResponseMetadata": {"HTTPStatusCode": 404}},
                "HeadObject",
            )
        return {}

    def delete_object(self, Bucket, Key):
        self.objects.pop((Bucket, Key), None)
        return {}

    def generate_presigned_url(self, operation, Params, ExpiresIn):
        return f"https://signed.example/{Params['Key']}?expires={ExpiresIn}"


class MockS3Session:
    def __init__(self, client):
        self.mock_client = client
        self.client_arguments = None

    def client(self, service, **kwargs):
        self.client_arguments = (service, kwargs)
        return self.mock_client


def _mock_s3(monkeypatch, *, bucket="test-bucket", endpoint=None,
             access_key=None, secret_key=None):
    import modules.storage as storage_module

    mock_client = MockS3Client()
    session = MockS3Session(mock_client)
    monkeypatch.setattr(storage_module.boto3.session, "Session", lambda: session)
    storage = S3Storage(
        bucket=bucket, endpoint_url=endpoint, access_key=access_key,
        secret_key=secret_key,
    )
    return storage, mock_client, session


def test_local_storage_round_trip_and_path_traversal(tmp_path):
    storage = LocalStorage(tmp_path)
    key = storage.save_bytes("uploads/old_images/test.png", b"image bytes")
    assert storage.exists(key)
    assert storage.read_bytes(key) == b"image bytes"
    assert storage.get_url(key) == "/media/file/uploads/old_images/test.png"
    assert storage.delete(key)
    assert not storage.exists(key)
    try:
        storage.read_bytes("../outside.txt")
    except StorageError:
        pass
    else:
        raise AssertionError("path traversal storage key was accepted")


def test_s3_backend_uses_environment_config_and_mocked_object_responses(
        monkeypatch):
    import modules.storage as storage_module

    client = MockS3Client()
    session = MockS3Session(client)
    monkeypatch.setattr(storage_module.boto3.session, "Session", lambda: session)
    monkeypatch.setenv("AWS_S3_BUCKET", "r2-test-bucket")
    backend = get_storage_backend({
        "STORAGE_BACKEND": "r2",
        "UPLOAD_FOLDER": Path("uploads"),
        "AWS_REGION": "auto",
        "S3_ENDPOINT_URL": "https://account.r2.example",
        "AWS_ACCESS_KEY_ID": "test-access-key",
        "AWS_SECRET_ACCESS_KEY": "test-secret-key",
    })

    service, options = session.client_arguments
    assert service == "s3"
    assert options["endpoint_url"] == "https://account.r2.example"
    assert options["aws_access_key_id"] == "test-access-key"
    assert options["aws_secret_access_key"] == "test-secret-key"
    assert backend.save_bytes("uploads/sample.png", b"png", "image/png")
    assert backend.read_bytes("uploads/sample.png") == b"png"
    assert backend.exists("uploads/sample.png")
    assert not backend.exists("uploads/missing.png")
    assert "signed.example/uploads/sample.png" in backend.get_url(
        "uploads/sample.png")
    assert backend.delete("uploads/sample.png")
    assert not backend.exists("uploads/sample.png")


def test_s3_storage_error_is_explicit(monkeypatch):
    storage, client, _ = _mock_s3(monkeypatch)

    def fail_upload(**kwargs):
        raise OSError("network unavailable")

    client.put_object = fail_upload
    try:
        storage.save_bytes("uploads/failure.png", b"data")
    except StorageError as exc:
        assert "cloud storage" in str(exc)
    else:
        raise AssertionError("cloud storage failure was not surfaced")


def _make_png():
    random = np.random.default_rng(42)
    pixels = random.integers(0, 256, (240, 320, 3), dtype=np.uint8)
    buffer = io.BytesIO()
    Image.fromarray(pixels).save(buffer, format="PNG")
    return buffer.getvalue()


def test_s3_upload_comparison_media_and_pdf_workflow(app, monkeypatch):
    storage, client, _ = _mock_s3(monkeypatch)
    app.extensions["geosage_storage"] = storage
    image_bytes = _make_png()
    with app.app_context():
        analyst = db.session.query(User).filter_by(
            email="analyst@geosage.test").one()
        parcel = LandParcel(owner=analyst, parcel_name="Cloud storage parcel")
        db.session.add(parcel)
        db.session.commit()
        parcel_id = parcel.id

    browser = app.test_client()
    browser.post("/login", data={
        "email": "analyst@geosage.test", "password": "Analyst@1234",
    })
    response = browser.post("/analysis/new", data={
        "parcel_id": parcel_id,
        "old_image": (io.BytesIO(image_bytes), "previous.png"),
        "new_image": (io.BytesIO(image_bytes), "recent.png"),
    }, content_type="multipart/form-data")
    assert response.status_code == 302

    with app.app_context():
        analysis = db.session.query(AnalysisResult).one()
        analysis_id = analysis.id
        artifacts = json.loads(analysis.artifacts or "{}")
        assert analysis.old_image.image_path in {
            key[1] for key in client.objects
        }
        assert analysis.new_image.image_path in {
            key[1] for key in client.objects
        }
        assert analysis.processing_metadata
        assert artifacts
        assert all(("test-bucket", key) in client.objects
                   for key in artifacts.values())

    image_response = browser.get(
        f"/media/image/{analysis.old_image_id}")
    assert image_response.status_code == 200
    assert image_response.data == image_bytes

    report_response = browser.get(f"/reports/{analysis_id}/download")
    assert report_response.status_code == 200
    assert report_response.mimetype == "application/pdf"
    assert report_response.data.startswith(b"%PDF")


def test_local_upload_comparison_media_and_pdf_workflow(app, tmp_path):
    storage = LocalStorage(tmp_path)
    app.extensions["geosage_storage"] = storage
    image_bytes = _make_png()
    with app.app_context():
        analyst = db.session.query(User).filter_by(
            email="analyst@geosage.test").one()
        parcel = LandParcel(owner=analyst, parcel_name="Local storage parcel")
        db.session.add(parcel)
        db.session.commit()
        parcel_id = parcel.id

    browser = app.test_client()
    browser.post("/login", data={
        "email": "analyst@geosage.test", "password": "Analyst@1234",
    })
    response = browser.post("/analysis/new", data={
        "parcel_id": parcel_id,
        "old_image": (io.BytesIO(image_bytes), "previous.png"),
        "new_image": (io.BytesIO(image_bytes), "recent.png"),
    }, content_type="multipart/form-data")
    assert response.status_code == 302

    with app.app_context():
        analysis = db.session.query(AnalysisResult).one()
        analysis_id = analysis.id
        image_id = analysis.old_image_id
        artifacts = json.loads(analysis.artifacts or "{}")
        assert analysis.processing_metadata
        assert artifacts
        assert all(storage.exists(key) for key in artifacts.values())
        image_key = analysis.old_image.image_path

    image_response = browser.get(f"/media/image/{image_id}")
    assert image_response.status_code == 200
    assert image_response.data == image_bytes
    assert browser.get(storage.get_url(image_key)).data == image_bytes

    for artifact_key in artifacts:
        artifact_response = browser.get(
            f"/media/artifact/{analysis_id}/{artifact_key}")
        assert artifact_response.status_code == 200
        assert storage.exists(artifacts[artifact_key])

    report_response = browser.get(f"/reports/{analysis_id}/download")
    assert report_response.status_code == 200
    assert report_response.mimetype == "application/pdf"
    assert report_response.data.startswith(b"%PDF")
