"""Private-by-default object storage with a local fallback adapter.

Keys use POSIX separators and are strictly relative. S3 credentials are
resolved by boto3's normal provider chain (instance profile, environment, or
developer profile); none are accepted in application configuration.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path, PurePosixPath
import mimetypes
import os
import tempfile
from typing import BinaryIO

from config import DATA_DIR
from backend.cloud_config import CloudConfig, get_config


class StorageError(RuntimeError):
    """Storage adapter operation failed."""


@dataclass(frozen=True)
class ObjectInfo:
    key: str
    size: int
    modified: datetime | None = None
    content_type: str | None = None
    metadata: dict[str, str] | None = None


def _key(value: str) -> str:
    raw = str(value).replace("\\", "/")
    path = PurePosixPath(raw)
    if not raw or raw.startswith("/") or any(p in ("", ".", "..") for p in path.parts):
        raise ValueError("Object key must be a non-empty relative path without traversal components.")
    if "\x00" in raw:
        raise ValueError("Object key contains an invalid character.")
    return path.as_posix()


def _size(stream: BinaryIO) -> int | None:
    try:
        return os.fstat(stream.fileno()).st_size
    except (AttributeError, OSError):
        try:
            position = stream.tell()
            stream.seek(0, os.SEEK_END)
            result = stream.tell()
            stream.seek(position)
            return result
        except (AttributeError, OSError):
            return None


class LocalStorage:
    def __init__(self, root: Path | str | None = None, max_upload_bytes: int = 50 * 1024 * 1024):
        self.root = Path(root or (DATA_DIR / "objects")).resolve()
        self.max_upload_bytes = int(max_upload_bytes)

    def _path(self, key: str) -> Path:
        rel = Path(*_key(key).split("/"))
        path = (self.root / rel).resolve()
        if path != self.root and self.root not in path.parents:
            raise ValueError("Object key escapes the local storage root.")
        return path

    def upload_file(self, key: str, filename: str | Path, *, content_type: str | None = None,
                    metadata: dict[str, str] | None = None) -> ObjectInfo:
        source = Path(filename)
        if not source.is_file():
            raise ValueError("Upload source must be an existing regular file.")
        if source.stat().st_size > self.max_upload_bytes:
            raise ValueError("File exceeds configured upload size limit.")
        with source.open("rb") as stream:
            return self.upload_stream(key, stream, content_type=content_type, metadata=metadata)

    def upload_stream(self, key: str, stream: BinaryIO, *, content_type: str | None = None,
                      metadata: dict[str, str] | None = None) -> ObjectInfo:
        path = self._path(key)
        size = _size(stream)
        if size is not None and size > self.max_upload_bytes:
            raise ValueError("File exceeds configured upload size limit.")
        path.parent.mkdir(parents=True, exist_ok=True)
        written = 0
        temp_name = None
        try:
            with tempfile.NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}.", suffix=".part", delete=False) as out:
                temp_name = out.name
                while True:
                    chunk = stream.read(1024 * 1024)
                    if not chunk:
                        break
                    written += len(chunk)
                    if written > self.max_upload_bytes:
                        raise ValueError("File exceeds configured upload size limit.")
                    out.write(chunk)
            os.replace(temp_name, path)
        except Exception:
            if temp_name:
                Path(temp_name).unlink(missing_ok=True)
            raise
        return self.head(key)

    def download_file(self, key: str, filename: str | Path) -> Path:
        source = self._path(key)
        if not source.is_file():
            raise FileNotFoundError(f"Object not found: {_key(key)}")
        if source.stat().st_size > self.max_upload_bytes:
            raise StorageError("Object exceeds configured download size limit.")
        target = Path(filename)
        target.parent.mkdir(parents=True, exist_ok=True)
        with source.open("rb") as inp, target.open("wb") as out:
            while chunk := inp.read(1024 * 1024):
                out.write(chunk)
        return target

    def exists(self, key: str) -> bool:
        return self._path(key).is_file()

    def head(self, key: str) -> ObjectInfo:
        path = self._path(key)
        if not path.is_file():
            raise FileNotFoundError(f"Object not found: {_key(key)}")
        stat = path.stat()
        return ObjectInfo(_key(key), stat.st_size, datetime.fromtimestamp(stat.st_mtime),
                          mimetypes.guess_type(path.name)[0], {})

    def list(self, prefix: str = "") -> list[ObjectInfo]:
        rel_prefix = _key(prefix) if prefix else ""
        start = self._path(rel_prefix) if rel_prefix else self.root
        if start.is_file():
            paths = [start]
        elif start.is_dir():
            paths = sorted(p for p in start.rglob("*") if p.is_file())
        else:
            paths = []
        return [self.head(p.relative_to(self.root).as_posix()) for p in paths]


class S3Storage:
    def __init__(self, bucket: str, region: str | None = None,
                 max_upload_bytes: int = 50 * 1024 * 1024, client=None):
        if not bucket:
            raise ValueError("A private S3 bucket name is required.")
        self.bucket = bucket
        self.max_upload_bytes = int(max_upload_bytes)
        if client is None:
            try:
                import boto3
                from botocore.config import Config
            except ImportError as exc:
                raise StorageError("S3 support is optional; install requirements-cloud.txt to enable it.") from exc
            client = boto3.client("s3", region_name=region or None,
                                  config=Config(retries={"max_attempts": 4, "mode": "standard"}))
        self.client = client

    def upload_file(self, key: str, filename: str | Path, *, content_type: str | None = None,
                    metadata: dict[str, str] | None = None) -> ObjectInfo:
        source = Path(filename)
        if not source.is_file():
            raise ValueError("Upload source must be an existing regular file.")
        if source.stat().st_size > self.max_upload_bytes:
            raise ValueError("File exceeds configured upload size limit.")
        extra = {"Metadata": metadata or {}}
        mime = content_type or mimetypes.guess_type(source.name)[0]
        if mime:
            extra["ContentType"] = mime
        try:
            self.client.upload_file(str(source), self.bucket, _key(key), ExtraArgs=extra)
            return self.head(key)
        except Exception as exc:
            raise StorageError(f"S3 upload failed for {_key(key)}: {exc}") from exc

    def upload_stream(self, key: str, stream: BinaryIO, *, content_type: str | None = None,
                      metadata: dict[str, str] | None = None) -> ObjectInfo:
        size = _size(stream)
        if size is None:
            raise ValueError("S3 stream uploads require a seekable stream with a known size.")
        if size > self.max_upload_bytes:
            raise ValueError("File exceeds configured upload size limit.")
        try:
            stream.seek(0)
            args = {"Bucket": self.bucket, "Key": _key(key), "Body": stream, "Metadata": metadata or {}}
            if content_type:
                args["ContentType"] = content_type
            self.client.put_object(**args)
            return self.head(key)
        except Exception as exc:
            raise StorageError(f"S3 upload failed for {_key(key)}: {exc}") from exc

    def download_file(self, key: str, filename: str | Path) -> Path:
        key = _key(key)
        info = self.head(key)
        if info.size > self.max_upload_bytes:
            raise StorageError("Object exceeds configured download size limit.")
        target = Path(filename)
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            self.client.download_file(self.bucket, key, str(target))
            return target
        except Exception as exc:
            target.unlink(missing_ok=True)
            raise StorageError(f"S3 download failed for {key}: {exc}") from exc

    def exists(self, key: str) -> bool:
        try:
            self.client.head_object(Bucket=self.bucket, Key=_key(key))
            return True
        except Exception as exc:
            response = getattr(exc, "response", {})
            code = str(response.get("Error", {}).get("Code", ""))
            status = response.get("ResponseMetadata", {}).get("HTTPStatusCode")
            if code in {"404", "NoSuchKey", "NotFound"} or status == 404:
                return False
            raise StorageError(f"S3 existence check failed for {_key(key)}: {exc}") from exc

    def head(self, key: str) -> ObjectInfo:
        key = _key(key)
        try:
            result = self.client.head_object(Bucket=self.bucket, Key=key)
            return ObjectInfo(key, int(result.get("ContentLength", 0)), result.get("LastModified"),
                              result.get("ContentType"), result.get("Metadata", {}))
        except Exception as exc:
            raise StorageError(f"S3 metadata lookup failed for {key}: {exc}") from exc

    def list(self, prefix: str = "") -> list[ObjectInfo]:
        prefix = _key(prefix) if prefix else ""
        try:
            paginator = self.client.get_paginator("list_objects_v2")
            objects = []
            for page in paginator.paginate(Bucket=self.bucket, Prefix=prefix):
                for item in page.get("Contents", []):
                    objects.append(ObjectInfo(item["Key"], int(item["Size"]), item.get("LastModified")))
            return objects
        except Exception as exc:
            raise StorageError(f"S3 listing failed for prefix {prefix!r}: {exc}") from exc


def get_storage(config: CloudConfig | None = None, *, local_root=None, s3_client=None):
    cfg = (config or get_config(service="storage")).validate("storage")
    if cfg.storage_backend == "local":
        return LocalStorage(local_root, cfg.max_upload_bytes)
    return S3Storage(cfg.s3_bucket, cfg.aws_region, cfg.max_upload_bytes, client=s3_client)
