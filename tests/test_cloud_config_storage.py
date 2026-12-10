import io
import json
from pathlib import Path

import pytest
from PIL import Image

from backend.cloud_config import CloudConfig, ConfigurationError
from backend.storage import LocalStorage, S3Storage, StorageError
from ai.sku110k_dataset import import_dataset_from_storage
from backend.postgres_support import translate_sql
from backend.db_migration import migrate_sqlite_to_postgres


def test_local_defaults_need_no_cloud_configuration():
    cfg = CloudConfig.from_env({}).validate()
    assert cfg.storage_backend == "local"
    assert cfg.database_backend == "sqlite"
    assert cfg.ml_backend == "local"
    assert cfg.iot_backend == "simulation"
    assert "database_url" not in repr(cfg)


@pytest.mark.parametrize("values", [
    {"STORAGE_BACKEND": "s3"},
    {"DATABASE_BACKEND": "postgres"},
    {"IOT_BACKEND": "aws_iot"},
])
def test_selected_cloud_adapters_require_only_their_configuration(values):
    with pytest.raises(ConfigurationError):
        CloudConfig.from_env(values).validate()


def test_sagemaker_training_can_be_configured_without_an_existing_endpoint():
    cfg = CloudConfig.from_env({"ML_BACKEND": "sagemaker", "AWS_REGION": "us-west-2"}).validate("ml")
    assert cfg.sagemaker_endpoint_name == ""


def test_cloud_backends_can_be_selected_independently():
    cfg = CloudConfig.from_env({
        "STORAGE_BACKEND": "s3", "S3_BUCKET": "private-bucket", "AWS_REGION": "us-west-2",
        "DATABASE_BACKEND": "sqlite", "ML_BACKEND": "local", "IOT_BACKEND": "simulation",
    }).validate()
    assert cfg.service_status() == {"storage": "configured", "database": "local", "ml": "local", "iot": "simulation"}


def test_postgres_is_disabled_until_cutover_verification_is_explicit():
    cfg = CloudConfig.from_env({"DATABASE_BACKEND": "postgres", "DATABASE_URL": "postgresql://local/app"})
    with pytest.raises(ConfigurationError, match="POSTGRES_CUTOVER_VALIDATED"):
        cfg.validate("database")
    approved = CloudConfig.from_env({"DATABASE_BACKEND": "postgres", "DATABASE_URL": "postgresql://local/app",
                                     "POSTGRES_CUTOVER_VALIDATED": "true"})
    assert approved.validate("database").postgres_cutover_validated


def test_invalid_optional_storage_settings_do_not_disable_sqlite():
    cfg = CloudConfig.from_env({"STORAGE_BACKEND": "s3", "MAX_CLOUD_UPLOAD_BYTES": "bad"})
    assert cfg.validate("database").database_backend == "sqlite"
    with pytest.raises(ConfigurationError, match="MAX_CLOUD_UPLOAD_BYTES"):
        cfg.validate("storage")


def test_local_storage_upload_download_list_metadata_and_missing(tmp_path):
    store = LocalStorage(tmp_path / "store")
    source = tmp_path / "photo.jpg"
    source.write_bytes(b"image-bytes")
    info = store.upload_file("product-images/sample.jpg", source, metadata={"source": "test"})
    assert info.size == 11
    assert info.content_type == "image/jpeg"
    assert store.exists("product-images/sample.jpg")
    assert store.list("product-images")[0].key == "product-images/sample.jpg"
    target = store.download_file("product-images/sample.jpg", tmp_path / "copy.jpg")
    assert target.read_bytes() == b"image-bytes"
    with pytest.raises(FileNotFoundError):
        store.download_file("missing.jpg", tmp_path / "missing.jpg")


def test_local_storage_rejects_traversal_and_oversized_file(tmp_path):
    store = LocalStorage(tmp_path / "store", max_upload_bytes=4)
    source = tmp_path / "too-large.bin"
    source.write_bytes(b"12345")
    with pytest.raises(ValueError, match="size limit"):
        store.upload_file("a.bin", source)
    with pytest.raises(ValueError, match="relative path"):
        store.exists("../outside")
    with pytest.raises(ValueError, match="relative path"):
        store.exists("/absolute")


class _Paginator:
    def paginate(self, **kwargs):
        yield {"Contents": [{"Key": "reports/one.json", "Size": 8}]}


class _FakeS3:
    def __init__(self):
        self.objects = {}

    def upload_file(self, filename, bucket, key, ExtraArgs):
        self.objects[key] = (Path(filename).read_bytes(), ExtraArgs)

    def put_object(self, Bucket, Key, Body, **kwargs):
        self.objects[Key] = (Body.read(), kwargs)

    def head_object(self, Bucket, Key):
        if Key not in self.objects:
            error = Exception("missing")
            error.response = {"Error": {"Code": "404"}, "ResponseMetadata": {"HTTPStatusCode": 404}}
            raise error
        content, args = self.objects[Key]
        return {"ContentLength": len(content), "Metadata": args.get("Metadata", {}), "ContentType": args.get("ContentType")}

    def download_file(self, bucket, key, filename):
        Path(filename).write_bytes(self.objects[key][0])

    def get_paginator(self, name):
        return _Paginator()


def test_s3_adapter_upload_download_missing_and_listing(tmp_path):
    client = _FakeS3()
    store = S3Storage("private-bucket", max_upload_bytes=100, client=client)
    stream = io.BytesIO(b"dataset")
    info = store.upload_stream("datasets/val.bin", stream, content_type="application/octet-stream", metadata={"version": "v1"})
    assert info.size == 7
    assert info.metadata == {"version": "v1"}
    assert store.exists("datasets/val.bin")
    assert not store.exists("datasets/missing.bin")
    target = store.download_file("datasets/val.bin", tmp_path / "val.bin")
    assert target.read_bytes() == b"dataset"
    assert store.list("reports")[0].key == "reports/one.json"


def test_s3_adapter_propagates_access_denied_as_storage_error():
    class Denied(_FakeS3):
        def head_object(self, Bucket, Key):
            error = Exception("denied")
            error.response = {"Error": {"Code": "AccessDenied"}, "ResponseMetadata": {"HTTPStatusCode": 403}}
            raise error

    store = S3Storage("private-bucket", client=Denied())
    with pytest.raises(StorageError, match="existence check failed"):
        store.exists("private/file")


def test_s3_adapter_enforces_size_limit(tmp_path):
    source = tmp_path / "large.bin"
    source.write_bytes(b"12345")
    store = S3Storage("private-bucket", max_upload_bytes=4, client=_FakeS3())
    with pytest.raises(ValueError, match="size limit"):
        store.upload_file("large.bin", source)


def _make_dataset(root):
    from ai.sku110k_dataset import annotation_dir, image_dir, manifest_path
    image_dir(root).mkdir(parents=True)
    annotation_dir(root).mkdir(parents=True)
    Image.new("RGB", (16, 12), "white").save(image_dir(root) / "sku110k_val_000001.jpg")
    (annotation_dir(root) / "sku110k_val_000001.json").write_text(json.dumps({
        "dataset": "SKU-110K", "split": "validation", "class_name": "object",
        "width": 16, "height": 12, "boxes_xywh": [[2, 3, 5, 4]],
    }))
    manifest_path(root).write_text(json.dumps({
        "dataset": "SKU-110K", "split": "validation", "image_count": 1,
        "annotation_count": 1,
    }))


def test_manifest_validated_dataset_can_be_imported_from_object_storage(tmp_path):
    source = tmp_path / "source"
    _make_dataset(source)
    store = LocalStorage(tmp_path / "object-store")
    for path in source.rglob("*"):
        if path.is_file():
            key = "smartfulfill/datasets/evaluation/" + path.relative_to(source).as_posix()
            store.upload_file(key, path)
    progress = []
    destination = tmp_path / "cache" / "sku110k"
    result = import_dataset_from_storage(store, "smartfulfill/datasets/evaluation", destination,
                                         lambda done, total, message: progress.append((done, total)))
    assert result["image_count"] == 1
    assert result["annotation_count"] == 1
    assert progress == [(1, 1)]
    assert (destination / "images/validation/sku110k_val_000001.jpg").is_file()


def test_dataset_import_rejects_invalid_annotation_and_preserves_destination(tmp_path):
    source = tmp_path / "source"
    _make_dataset(source)
    bad_annotation = source / "annotations/validation/sku110k_val_000001.json"
    payload = json.loads(bad_annotation.read_text())
    payload["boxes_xywh"] = []
    bad_annotation.write_text(json.dumps(payload))
    store = LocalStorage(tmp_path / "object-store")
    for path in source.rglob("*"):
        if path.is_file():
            store.upload_file("dataset/" + path.relative_to(source).as_posix(), path)
    destination = tmp_path / "cache" / "existing"
    with pytest.raises(ValueError, match="no SKU-110K object"):
        import_dataset_from_storage(store, "dataset", destination)
    assert not destination.exists()


def test_postgres_adapter_translates_application_sql_and_preserves_insert_ids():
    sql, returns_id = translate_sql("INSERT INTO orders(customer,status) VALUES(?,'PENDING')")
    assert sql == "INSERT INTO orders(customer,status) VALUES(%s,'PENDING') RETURNING id"
    assert returns_id
    sql, returns_id = translate_sql("INSERT OR IGNORE INTO activity_log(event_type,message,details_json) VALUES(?,?,?)")
    assert sql.endswith("ON CONFLICT DO NOTHING RETURNING id")
    assert sql.count("%s") == 3
    assert returns_id


def test_postgres_adapter_translates_sqlite_dates_and_scalar_max():
    date_sql, _ = translate_sql("SELECT date(COALESCE(o.completed_at,o.created_at)) day FROM orders o")
    range_sql, _ = translate_sql("SELECT date('now', ?) WHERE created_at<CURRENT_TIMESTAMP")
    battery_sql, _ = translate_sql("UPDATE robot_runtime SET battery_pct=MAX(0,battery_pct-?) WHERE robot_id=?")
    assert "CAST(COALESCE(o.completed_at,o.created_at) AS DATE)" in date_sql
    assert "CURRENT_DATE + %s::interval" in range_sql
    assert "GREATEST(0,battery_pct-%s)" in battery_sql


def test_postgres_migration_refuses_remote_target_before_connecting(tmp_path):
    source = tmp_path / "source.db"
    source.touch()
    with pytest.raises(ValueError, match="Remote PostgreSQL migration is disabled"):
        migrate_sqlite_to_postgres(source, "postgresql://user:secret@db.example.com/app")
