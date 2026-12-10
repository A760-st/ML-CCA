"""Explicit SageMaker training and inference operations.

No job or endpoint is created at import/startup. Training calls require a
validated dataset manifest, an explicit user call, a compatible caller-owned
container, S3 output location, and a bounded CPU resource selection.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import io
import json
import re
import math
import tempfile
from pathlib import Path
from typing import Callable

from backend.cloud_config import CloudConfig, get_config


JOB_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{0,62}$")
CPU_INSTANCES = {"ml.m5.large", "ml.m5.xlarge", "ml.c5.large", "ml.c5.xlarge"}


class SageMakerError(RuntimeError):
    pass


@dataclass(frozen=True)
class VerifiedTrainingDataset:
    s3_uri: str
    dataset_id: str
    split: str
    image_count: int
    annotation_count: int
    manifest_sha256: str
    validated_at: str


def upload_validated_dataset(storage, dataset_root: Path | str, prefix: str, progress=None) -> VerifiedTrainingDataset:
    """Validate labeled local data, upload files individually, and verify S3 copy."""
    from ai.sku110k_dataset import validate_local_dataset, import_dataset_from_storage
    root = Path(dataset_root)
    meta = validate_local_dataset(root)
    prefix = str(prefix).strip().strip("/")
    if not prefix or any(part in (".", "..") for part in prefix.replace("\\", "/").split("/")):
        raise ValueError("Provide a safe versioned S3 dataset prefix.")
    files = [root / "dataset_manifest.json"]
    files += sorted((root / "images" / "validation").glob("*.jpg"))
    files += sorted((root / "annotations" / "validation").glob("*.json"))
    if len(files) != 1 + meta["image_count"] * 2:
        raise ValueError("Validated dataset files do not match the manifest image count.")
    for index, path in enumerate(files, 1):
        key = f"{prefix}/{path.relative_to(root).as_posix()}"
        storage.upload_file(key, path, metadata={"dataset": meta["dataset"], "split": meta["split"]})
        if progress:
            progress(index, len(files), f"Uploaded and validating labeled dataset object {index} of {len(files)}.")
    with tempfile.TemporaryDirectory(prefix="smartfulfill-dataset-verify-") as temp:
        verified = import_dataset_from_storage(storage, prefix, Path(temp) / "verified")
    manifest_bytes = (root / "dataset_manifest.json").read_bytes()
    return VerifiedTrainingDataset(
        s3_uri=f"s3://{getattr(storage, 'bucket', '')}/{prefix}",
        dataset_id=verified["dataset"], split=verified["split"],
        image_count=verified["image_count"], annotation_count=verified["annotation_count"],
        manifest_sha256=hashlib.sha256(manifest_bytes).hexdigest(),
        validated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )


def save_model_version_record(storage, *, model_name: str, version: str, training_status: str,
                              training_job: str, artifact_uri: str,
                              dataset: VerifiedTrainingDataset, evaluation: dict | None = None) -> str:
    """Write a versioned model manifest; promotion always remains separate."""
    token = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
    if not token.fullmatch(model_name) or not token.fullmatch(version):
        raise ValueError("Model name and version must be safe path components.")
    if training_status != "Completed":
        raise ValueError("Only a completed SageMaker training job can be registered.")
    if not artifact_uri.startswith("s3://") or not training_job:
        raise ValueError("Training artifact URI and job identifier are required.")
    record = {
        "model_name": model_name, "version": version, "training_job": training_job,
        "artifact_uri": artifact_uri, "dataset": {
            "id": dataset.dataset_id, "split": dataset.split, "s3_uri": dataset.s3_uri,
            "images": dataset.image_count, "annotations": dataset.annotation_count,
            "manifest_sha256": dataset.manifest_sha256,
        },
        "status": "PENDING_EVALUATION", "evaluation": None,
    }
    if evaluation is not None:
        required = {"precision", "recall", "f1", "map50", "map50_95",
                    "evaluated_image_count", "evaluated_at", "model_checkpoint"}
        if not isinstance(evaluation, dict) or not required.issubset(evaluation):
            raise ValueError("Evaluation record is missing measured metrics or checkpoint metadata.")
        if evaluation["evaluated_image_count"] <= 0 or not evaluation["evaluated_at"]:
            raise ValueError("Evaluation record must contain a dated, non-empty evaluation run.")
        for key in ("precision", "recall", "f1", "map50", "map50_95"):
            value = evaluation[key]
            if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value) or not 0 <= value <= 1:
                raise ValueError(f"Evaluation metric {key} must be a finite measured value between zero and one.")
        record["evaluation"] = evaluation
        record["status"] = "PENDING_APPROVAL"
    record["created_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    key = f"smartfulfill/models/detection/{model_name}/{version}/model_manifest.json"
    storage.upload_stream(key, io.BytesIO(json.dumps(record, indent=2).encode()),
                          content_type="application/json", metadata={"model-version": version, "status": record["status"]})
    return key


def approve_model_version(storage, key: str, approved_by: str) -> dict:
    """Human-approved metadata transition; never changes the active app model."""
    approved_by = str(approved_by).strip()
    if not approved_by or len(approved_by) > 128:
        raise ValueError("A short approver identity is required.")
    with tempfile.TemporaryDirectory(prefix="smartfulfill-model-record-") as folder:
        path = storage.download_file(key, Path(folder) / "manifest.json")
        record = json.loads(Path(path).read_text(encoding="utf-8"))
    if record.get("status") != "PENDING_APPROVAL" or not record.get("evaluation"):
        raise ValueError("Model requires a completed evaluation before approval.")
    record["status"] = "APPROVED"
    record["approved_by"] = approved_by
    record["approved_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    storage.upload_stream(key, io.BytesIO(json.dumps(record, indent=2).encode()),
                          content_type="application/json", metadata={"model-version": record["version"], "status": "APPROVED"})
    return record


@dataclass
class SageMakerAdapter:
    region: str
    endpoint_name: str = ""
    client: object | None = None
    runtime_client: object | None = None

    def __post_init__(self):
        if self.client is None or self.runtime_client is None:
            try:
                import boto3
                from botocore.config import Config
            except ImportError as exc:
                raise SageMakerError("SageMaker support is optional; install requirements-cloud.txt.") from exc
            retry = Config(retries={"max_attempts": 3, "mode": "standard"}, connect_timeout=5, read_timeout=30)
            if self.client is None:
                self.client = boto3.client("sagemaker", region_name=self.region or None, config=retry)
            if self.runtime_client is None:
                self.runtime_client = boto3.client(
                    "sagemaker-runtime", region_name=self.region or None,
                    config=Config(retries={"max_attempts": 1}, connect_timeout=5, read_timeout=30),
                )

    @classmethod
    def from_config(cls, config: CloudConfig | None = None, **clients):
        cfg = (config or get_config(service="ml")).validate("ml")
        return cls(cfg.aws_region, cfg.sagemaker_endpoint_name, **clients)

    def build_training_request(self, *, job_name: str, role_arn: str, training_image_uri: str,
                               validated_dataset: VerifiedTrainingDataset, output_s3_uri: str,
                               instance_type: str = "ml.m5.large",
                               max_runtime_seconds: int = 3600) -> dict:
        if not JOB_NAME.fullmatch(job_name) or not job_name.startswith("smartfulfill-"):
            raise ValueError("Training job name must start with smartfulfill- and contain only letters, digits, or hyphens.")
        if not role_arn.startswith("arn:") or ":role/" not in role_arn:
            raise ValueError("A caller-authorised SageMaker execution role ARN is required.")
        if not training_image_uri.startswith(("123456789012.dkr.ecr.", "public.ecr.aws/")) and ".dkr.ecr." not in training_image_uri:
            raise ValueError("Training image must be an explicit ECR container URI.")
        if not isinstance(validated_dataset, VerifiedTrainingDataset):
            raise ValueError("Use upload_validated_dataset to validate labels and upload the manifest before training.")
        if validated_dataset.dataset_id != "SKU-110K" or validated_dataset.split != "validation":
            raise ValueError("Only a validated SKU-110K labeled dataset is accepted by this training workflow.")
        if not validated_dataset.s3_uri.startswith("s3://") or not output_s3_uri.startswith("s3://"):
            raise ValueError("Training data and output must use explicit S3 URIs.")
        if instance_type not in CPU_INSTANCES:
            raise ValueError(f"Training instance must be a bounded CPU type: {', '.join(sorted(CPU_INSTANCES))}.")
        if not 60 <= int(max_runtime_seconds) <= 4 * 60 * 60:
            raise ValueError("Training runtime must be between one minute and four hours.")
        return {
            "TrainingJobName": job_name,
            "RoleArn": role_arn,
            "AlgorithmSpecification": {"TrainingImage": training_image_uri, "TrainingInputMode": "File"},
            "InputDataConfig": [{
                "ChannelName": "training",
                "DataSource": {"S3DataSource": {
                    "S3DataType": "S3Prefix", "S3Uri": validated_dataset.s3_uri,
                    "S3DataDistributionType": "FullyReplicated",
                }},
            }],
            "OutputDataConfig": {"S3OutputPath": output_s3_uri},
            "ResourceConfig": {"InstanceType": instance_type, "InstanceCount": 1, "VolumeSizeInGB": 30},
            "StoppingCondition": {"MaxRuntimeInSeconds": int(max_runtime_seconds)},
            "EnableNetworkIsolation": True,
        }

    def start_training(self, **kwargs) -> dict:
        request = self.build_training_request(**kwargs)
        try:
            response = self.client.create_training_job(**request)
            return {"job_name": request["TrainingJobName"], "status": "submitted",
                    "request_id": response.get("ResponseMetadata", {}).get("RequestId")}
        except Exception as exc:
            raise SageMakerError(f"Training job request failed ({type(exc).__name__}).") from exc

    def training_status(self, job_name: str) -> dict:
        if not JOB_NAME.fullmatch(job_name):
            raise ValueError("Invalid SageMaker training job name.")
        try:
            result = self.client.describe_training_job(TrainingJobName=job_name)
            return {
                "job_name": result["TrainingJobName"],
                "status": result["TrainingJobStatus"],
                "failure_reason": result.get("FailureReason"),
                "artifact_uri": result.get("ModelArtifacts", {}).get("S3ModelArtifacts"),
                "training_start_time": result.get("TrainingStartTime"),
                "training_end_time": result.get("TrainingEndTime"),
            }
        except Exception as exc:
            raise SageMakerError(f"Training status request failed ({type(exc).__name__}).") from exc

    def infer(self, payload: dict, *, endpoint_name: str | None = None) -> dict:
        endpoint = endpoint_name or self.endpoint_name
        if not endpoint or len(endpoint) > 63 or not re.fullmatch(r"[A-Za-z0-9-]+", endpoint):
            raise ValueError("A valid, explicitly configured endpoint name is required.")
        if not isinstance(payload, dict) or len(json.dumps(payload).encode("utf-8")) > 5 * 1024 * 1024:
            raise ValueError("Inference input must be a JSON object under 5 MiB.")
        try:
            response = self.runtime_client.invoke_endpoint(
                EndpointName=endpoint, ContentType="application/json",
                Body=json.dumps(payload, separators=(",", ":")).encode("utf-8"),
            )
            body = response["Body"].read(5 * 1024 * 1024 + 1)
            if len(body) > 5 * 1024 * 1024:
                raise SageMakerError("Endpoint response exceeds 5 MiB.")
            result = json.loads(body.decode("utf-8"))
            if not isinstance(result, dict):
                raise SageMakerError("Endpoint response must be a JSON object.")
            return result
        except SageMakerError:
            raise
        except Exception as exc:
            raise SageMakerError(f"Endpoint inference failed ({type(exc).__name__}).") from exc


def infer_with_local_fallback(remote: Callable[[], dict], local: Callable[[], dict], *, allow_fallback=True) -> dict:
    """Run remote inference if configured; optionally fall back to local output."""
    try:
        return {"backend": "sagemaker", "result": remote(), "fallback": False}
    except Exception as exc:
        if not allow_fallback:
            raise
        return {"backend": "local", "result": local(), "fallback": True,
                "remote_error": type(exc).__name__}
