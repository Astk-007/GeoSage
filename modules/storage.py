"""Local and S3-compatible file storage for uploaded and generated files."""
import logging
import mimetypes
import os
from pathlib import Path, PurePosixPath
from urllib.parse import quote

import boto3
from botocore.config import Config as BotoConfig
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)


class StorageError(Exception):
    """Raised when a configured storage operation cannot be completed."""


class StorageBackend:
    """Storage interface used by application flows."""

    def save_bytes(self, key: str, data: bytes, content_type=None) -> str:
        raise NotImplementedError

    def read_bytes(self, key: str) -> bytes:
        raise NotImplementedError

    def exists(self, key: str) -> bool:
        raise NotImplementedError

    def delete(self, key: str) -> bool:
        raise NotImplementedError

    def get_url(self, key: str) -> str:
        raise NotImplementedError

    def save(self, source_path: Path, destination_key: str) -> str:
        """Save a local source file using the same key semantics as save_bytes."""
        source_path = Path(source_path)
        content_type = mimetypes.guess_type(source_path.name)[0]
        return self.save_bytes(destination_key, source_path.read_bytes(), content_type)


class LocalStorage(StorageBackend):
    """Filesystem backend rooted at the project data directory."""

    def __init__(self, base_path: Path):
        self.base_path = Path(base_path).resolve()
        self.base_path.mkdir(parents=True, exist_ok=True)

    def _path_for_key(self, key: str) -> Path:
        normalized = str(key).replace("\\", "/")
        relative = PurePosixPath(normalized)
        if relative.is_absolute() or not relative.parts or ".." in relative.parts:
            raise StorageError("Invalid storage key.")
        path = (self.base_path / Path(*relative.parts)).resolve()
        try:
            path.relative_to(self.base_path)
        except ValueError as exc:
            raise StorageError("Invalid storage key.") from exc
        return path

    def save_bytes(self, key: str, data: bytes, content_type=None) -> str:
        path = self._path_for_key(key)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        except OSError as exc:
            logger.warning("Unable to save local storage key %s (%s)",
                           key, type(exc).__name__)
            raise StorageError("Unable to save the file to local storage.") from exc
        return PurePosixPath(str(key).replace("\\", "/")).as_posix()

    def read_bytes(self, key: str) -> bytes:
        path = self._path_for_key(key)
        try:
            return path.read_bytes()
        except FileNotFoundError:
            raise
        except OSError as exc:
            raise StorageError("Unable to read the stored file.") from exc

    def exists(self, key: str) -> bool:
        return self._path_for_key(key).is_file()

    def delete(self, key: str) -> bool:
        path = self._path_for_key(key)
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False
        except OSError as exc:
            logger.warning("Unable to delete local storage key %s (%s)",
                           key, type(exc).__name__)
            return False

    def get_url(self, key: str) -> str:
        normalized = PurePosixPath(str(key).replace("\\", "/")).as_posix()
        return "/media/file/" + quote(normalized, safe="/")


class S3Storage(StorageBackend):
    """S3-compatible backend, including Cloudflare R2."""

    def __init__(self, bucket: str, region: str = "us-east-1",
                 endpoint_url: str = None, access_key: str = None,
                 secret_key: str = None, session_token: str = None,
                 public_base_url: str = None):
        self.bucket = bucket
        self.public_base_url = public_base_url
        session = boto3.session.Session()
        self.client = session.client(
            "s3",
            region_name=region,
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            aws_session_token=session_token,
            config=BotoConfig(signature_version="s3v4"),
        )

    @staticmethod
    def _key(key):
        normalized = str(key).replace("\\", "/")
        relative = PurePosixPath(normalized)
        if relative.is_absolute() or not relative.parts or ".." in relative.parts:
            raise StorageError("Invalid storage key.")
        return relative.as_posix()

    def save_bytes(self, key: str, data: bytes, content_type=None) -> str:
        key = self._key(key)
        try:
            self.client.put_object(
                Bucket=self.bucket,
                Key=key,
                Body=data,
                ContentType=content_type or mimetypes.guess_type(key)[0]
                or "application/octet-stream",
            )
        except Exception as exc:
            logger.warning("Unable to upload storage key %s (%s)",
                           key, type(exc).__name__)
            raise StorageError("Unable to upload the file to cloud storage.") from exc
        return key

    def read_bytes(self, key: str) -> bytes:
        key = self._key(key)
        try:
            response = self.client.get_object(Bucket=self.bucket, Key=key)
            body = response["Body"]
            try:
                return body.read()
            finally:
                close = getattr(body, "close", None)
                if close:
                    close()
        except Exception as exc:
            logger.warning("Unable to read storage key %s (%s)",
                           key, type(exc).__name__)
            raise StorageError("Unable to retrieve the file from cloud storage.") from exc

    def exists(self, key: str) -> bool:
        key = self._key(key)
        try:
            self.client.head_object(Bucket=self.bucket, Key=key)
            return True
        except ClientError as exc:
            error = exc.response.get("Error", {})
            status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
            if error.get("Code") in {"404", "NoSuchKey", "NotFound"} or status == 404:
                return False
            logger.warning("Unable to check storage key %s (%s)",
                           key, error.get("Code", "ClientError"))
            raise StorageError("Unable to check cloud storage.") from exc
        except Exception as exc:
            logger.warning("Unable to check storage key %s (%s)",
                           key, type(exc).__name__)
            raise StorageError("Unable to check cloud storage.") from exc

    def delete(self, key: str) -> bool:
        key = self._key(key)
        try:
            self.client.delete_object(Bucket=self.bucket, Key=key)
            return True
        except Exception as exc:
            logger.warning("Unable to delete storage key %s (%s)",
                           key, type(exc).__name__)
            return False

    def get_url(self, key: str) -> str:
        key = self._key(key)
        if self.public_base_url:
            return f"{self.public_base_url.rstrip('/')}/{quote(key, safe='/')}"
        try:
            return self.client.generate_presigned_url(
                "get_object",
                Params={"Bucket": self.bucket, "Key": key},
                ExpiresIn=3600,
            )
        except Exception as exc:
            logger.warning("Unable to create URL for storage key %s (%s)",
                           key, type(exc).__name__)
            raise StorageError("Unable to create a cloud file URL.") from exc


def get_storage_backend(config) -> StorageBackend:
    """Build the configured backend; local storage remains the default."""
    def value(name, default=None):
        if hasattr(config, "get"):
            return config.get(name, default)
        return getattr(config, name, default)

    backend = str(value("STORAGE_BACKEND", "local")).lower()
    if backend == "local":
        return LocalStorage(Path(value("UPLOAD_FOLDER")).parent)
    if backend not in {"s3", "r2"}:
        raise StorageError(f"Unsupported storage backend '{backend}'.")

    bucket = value("AWS_S3_BUCKET") or os.environ.get("AWS_S3_BUCKET")
    if not bucket:
        raise StorageError("S3/R2 storage requires AWS_S3_BUCKET to be configured.")
    return S3Storage(
        bucket=bucket,
        region=value("AWS_REGION") or os.environ.get("AWS_REGION")
        or "us-east-1",
        endpoint_url=value("S3_ENDPOINT_URL")
        or os.environ.get("S3_ENDPOINT_URL"),
        access_key=value("AWS_ACCESS_KEY_ID")
        or os.environ.get("AWS_ACCESS_KEY_ID"),
        secret_key=value("AWS_SECRET_ACCESS_KEY")
        or os.environ.get("AWS_SECRET_ACCESS_KEY"),
        session_token=value("AWS_SESSION_TOKEN")
        or os.environ.get("AWS_SESSION_TOKEN"),
        public_base_url=value("S3_PUBLIC_BASE_URL")
        or os.environ.get("S3_PUBLIC_BASE_URL"),
    )
