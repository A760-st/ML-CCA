import io
import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from PIL import Image

from backend.iot_adapter import (
    CommandLedger, IoTCoreAdapter, IoTError, process_acknowledgement,
    validate_command, validate_telemetry,
)
from backend.sagemaker_adapter import (
    SageMakerAdapter, VerifiedTrainingDataset, approve_model_version,
    infer_with_local_fallback, save_model_version_record, upload_validated_dataset,
)
from backend.storage import LocalStorage
import ai.evaluation as evaluation


class _Body:
    def __init__(self, data):
        self.stream = io.BytesIO(data)

    def read(self, size=-1):
        return self.stream.read(size)


class _SageMaker:
    def __init__(self):
        self.request = None

    def create_training_job(self, **kwargs):
        self.request = kwargs
        return {"ResponseMetadata": {"RequestId": "req-test"}}

    def describe_training_job(self, **kwargs):
        return {"TrainingJobName": kwargs["TrainingJobName"], "TrainingJobStatus": "Completed",
                "ModelArtifacts": {"S3ModelArtifacts": "s3://models/model.tar.gz"}}


class _SageMakerRuntime:
    def __init__(self, body=b'{"detections":[]}'):
        self.response_body = body
        self.request = None

    def invoke_endpoint(self, **kwargs):
        self.request = kwargs
        return {"Body": _Body(self.response_body)}


def test_sagemaker_training_requires_validated_data_and_bounded_cpu():
    client, runtime = _SageMaker(), _SageMakerRuntime()
    adapter = SageMakerAdapter("us-east-1", client=client, runtime_client=runtime)
    args = dict(job_name="smartfulfill-sku110k-train-v1", role_arn="arn:aws:iam::000000000000:role/sm-trainer",
                training_image_uri="000000000000.dkr.ecr.us-east-1.amazonaws.com/trainer:latest",
                validated_dataset=VerifiedTrainingDataset("s3://private/datasets/v1/", "SKU-110K",
                    "validation", 50, 8000, "0" * 64, "2026-01-01T00:00:00Z"),
                output_s3_uri="s3://private/models/")
    request = adapter.build_training_request(**args)
    assert request["ResourceConfig"]["InstanceType"] == "ml.m5.large"
    assert request["ResourceConfig"]["InstanceCount"] == 1
    assert request["StoppingCondition"]["MaxRuntimeInSeconds"] == 3600
    assert request["EnableNetworkIsolation"] is True
    assert adapter.start_training(**args)["status"] == "submitted"
    assert adapter.training_status("smartfulfill-sku110k-train-v1")["artifact_uri"] == "s3://models/model.tar.gz"
    with pytest.raises(ValueError, match="Use upload_validated_dataset"):
        adapter.build_training_request(**{**args, "validated_dataset": "s3://private/unverified"})
    with pytest.raises(ValueError, match="CPU type"):
        adapter.build_training_request(**{**args, "instance_type": "ml.g5.xlarge"})


def test_sagemaker_inference_validates_json_and_supports_local_fallback():
    runtime = _SageMakerRuntime()
    adapter = SageMakerAdapter("us-east-1", endpoint_name="warehouse-model-v1",
                               client=_SageMaker(), runtime_client=runtime)
    assert adapter.infer({"image": "base64"}) == {"detections": []}
    assert runtime.request["ContentType"] == "application/json"
    with pytest.raises(ValueError, match="JSON object"):
        adapter.infer([])
    result = infer_with_local_fallback(lambda: (_ for _ in ()).throw(TimeoutError()),
                                       lambda: {"detections": ["local"]})
    assert result["backend"] == "local" and result["fallback"]
    assert result["result"] == {"detections": ["local"]}
    with pytest.raises(TimeoutError):
        infer_with_local_fallback(lambda: (_ for _ in ()).throw(TimeoutError()),
                                  lambda: {}, allow_fallback=False)


def test_iot_validates_telemetry_and_command_freshness():
    now = datetime.now(timezone.utc)
    telemetry = validate_telemetry({
        "robot_id": "R-01", "timestamp": now.isoformat(), "position": {"x": 2, "y": 3},
        "status": "NAVIGATING", "battery_pct": 87, "simulated": True,
    })
    assert telemetry["simulated"] is True
    with pytest.raises(ValueError, match="outside"):
        validate_telemetry({**telemetry, "position": {"x": 20, "y": 3}})
    command = {"command_id": str(uuid4()), "robot_id": "R-01", "timestamp": now.isoformat(),
               "command_type": "PAUSE", "parameters": {}}
    assert validate_command(command, now=now)["command_type"] == "PAUSE"
    with pytest.raises(ValueError, match="freshness"):
        validate_command({**command, "timestamp": "2000-01-01T00:00:00+00:00"}, now=now)


class _Mqtt:
    def __init__(self):
        self.published = []
        self.rc = 0

    def tls_set(self, **kwargs):
        self.tls = kwargs

    def connect(self, *args, **kwargs):
        self.connected_to = (args, kwargs)

    def subscribe(self, *args, **kwargs):
        self.subscription = (args, kwargs)

    def loop_start(self):
        self.on_connect(self, None, None, 0, None)

    def loop_stop(self):
        pass

    def disconnect(self):
        pass

    def publish(self, topic, payload, qos):
        self.published.append((topic, json.loads(payload), qos))
        return type("Result", (), {"rc": self.rc})()


def test_iot_tls_publish_deduplication_and_acknowledgement(tmp_path):
    cert, key, ca = (tmp_path / name for name in ("device.crt", "device.key", "root.pem"))
    for path in (cert, key, ca):
        path.write_text("test-only")
    mqtt = _Mqtt()
    adapter = IoTCoreAdapter("example-ats.iot.us-east-1.amazonaws.com", "us-east-1", "sim-r01",
                             cert, key, ca, mqtt)
    adapter.connect()
    ledger = CommandLedger(tmp_path / "iot" / "ledger.db")
    command = {"command_id": str(uuid4()), "robot_id": "R-01",
               "timestamp": datetime.now(timezone.utc).isoformat(), "command_type": "PAUSE", "parameters": {}}
    first = adapter.publish_command(command, ledger)
    second = adapter.publish_command(command, ledger)
    assert first["status"] == "published"
    assert second["status"] == "duplicate"
    assert mqtt.published[0][0] == "smartfulfill/robots/R-01/commands"
    ack = process_acknowledgement({"command_id": command["command_id"], "robot_id": "R-01", "status": "ACCEPTED"}, ledger)
    assert ack["status"] == "ACCEPTED"
    with pytest.raises(ValueError, match="does not match"):
        process_acknowledgement({"command_id": str(uuid4()), "robot_id": "R-01", "status": "COMPLETED"}, ledger)
    adapter.disconnect()


def test_iot_disconnected_commands_are_not_claimed(tmp_path):
    cert, key, ca = (tmp_path / name for name in ("device.crt", "device.key", "root.pem"))
    for path in (cert, key, ca):
        path.write_text("test-only")
    mqtt = _Mqtt()
    adapter = IoTCoreAdapter("example-ats.iot.us-east-1.amazonaws.com", "us-east-1", "sim-r01",
                             cert, key, ca, mqtt)
    ledger = CommandLedger(tmp_path / "ledger.db")
    command = {"command_id": str(uuid4()), "robot_id": "R-01",
               "timestamp": datetime.now(timezone.utc).isoformat(), "command_type": "PAUSE", "parameters": {}}
    with pytest.raises(IoTError, match="disconnected"):
        adapter.publish_command(command, ledger)
    adapter.connect()
    assert adapter.publish_command(command, ledger)["status"] == "published"


def test_sagemaker_dataset_upload_checks_image_labels_and_s3_copy(tmp_path):
    root = tmp_path / "dataset"
    (root / "images" / "validation").mkdir(parents=True)
    (root / "annotations" / "validation").mkdir(parents=True)
    Image.new("RGB", (16, 12), "white").save(root / "images" / "validation" / "sku110k_val_000001.jpg")
    (root / "annotations" / "validation" / "sku110k_val_000001.json").write_text(json.dumps({
        "dataset": "SKU-110K", "split": "validation", "class_name": "object",
        "width": 16, "height": 12, "boxes_xywh": [[2, 3, 5, 4]],
    }))
    (root / "dataset_manifest.json").write_text(json.dumps({
        "dataset": "SKU-110K", "split": "validation", "image_count": 1,
        "annotation_count": 1,
    }))

    class LocalBucket(LocalStorage):
        bucket = "private-training-bucket"

    dataset = upload_validated_dataset(LocalBucket(tmp_path / "s3-mock"), root, "datasets/sku-v1")
    assert dataset.s3_uri == "s3://private-training-bucket/datasets/sku-v1"
    assert dataset.image_count == 1 and dataset.annotation_count == 1
    assert len(dataset.manifest_sha256) == 64


def test_labelled_evaluation_uses_configured_sagemaker_checkpoint_without_local_model(tmp_path, monkeypatch):
    root = tmp_path / "dataset"
    (root / "images" / "validation").mkdir(parents=True)
    (root / "annotations" / "validation").mkdir(parents=True)
    Image.new("RGB", (16, 12), "white").save(root / "images" / "validation" / "sku110k_val_000001.jpg")
    (root / "annotations" / "validation" / "sku110k_val_000001.json").write_text(json.dumps({
        "dataset": "SKU-110K", "split": "validation", "class_name": "object",
        "width": 16, "height": 12, "boxes_xywh": [[2, 3, 5, 4]],
    }))
    (root / "dataset_manifest.json").write_text(json.dumps({
        "dataset": "SKU-110K", "display_name": "SKU-110K test", "split": "validation",
        "image_count": 1, "annotation_count": 1,
    }))
    cfg = SimpleNamespace(ml_backend="sagemaker", sagemaker_endpoint_name="eval-endpoint")
    monkeypatch.setattr(evaluation, "get_config", lambda **kwargs: cfg)
    monkeypatch.setattr(evaluation, "get_model", lambda *args: pytest.fail("Local model should not load for remote evaluation"))

    class FakeSageMaker:
        @classmethod
        def from_config(cls):
            return cls()
        def infer(self, payload):
            return {"detections": [{"class": "object", "confidence": 0.9, "box": [2, 3, 7, 7]}]}

    monkeypatch.setattr("ai.detector.get_config", lambda **kwargs: cfg)
    monkeypatch.setattr("backend.sagemaker_adapter.SageMakerAdapter.from_config", FakeSageMaker.from_config)
    result = evaluation.evaluate_dataset(root)
    assert result["model_checkpoint"] == "SageMaker endpoint:eval-endpoint"
    assert result["device"] == "SageMaker endpoint"
    assert result["precision"] == 1.0
    assert result["recall"] == 1.0
    assert result["evaluated_image_count"] == 1


def test_model_version_registry_requires_measured_eval_and_explicit_approval(tmp_path):
    store = LocalStorage(tmp_path / "model-registry")
    dataset = VerifiedTrainingDataset("s3://private/datasets/v1", "SKU-110K",
                                      "validation", 50, 100, "0" * 64, "2026-01-01T00:00:00Z")
    base = dict(model_name="retail-detector", version="1.0.0", training_status="Completed",
                training_job="job-123", artifact_uri="s3://private/model.tar.gz", dataset=dataset)
    with pytest.raises(ValueError, match="Evaluation record"):
        save_model_version_record(store, **base, evaluation={"precision": 0.9})
    metrics = {"precision": 0.8, "recall": 0.7, "f1": 0.75, "map50": 0.6,
               "map50_95": 0.4, "evaluated_image_count": 50,
               "evaluated_at": "2026-01-01T00:00:00Z", "model_checkpoint": "s3://private/model.tar.gz"}
    key = save_model_version_record(store, **base, evaluation=metrics)
    record = approve_model_version(store, key, "reviewer")
    assert record["status"] == "APPROVED"
    assert record["approved_by"] == "reviewer"
    assert record["artifact_uri"] == "s3://private/model.tar.gz"

