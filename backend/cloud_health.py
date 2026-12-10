"""Non-invasive cloud configuration status and explicitly requested probes."""
from __future__ import annotations

from backend.cloud_config import CloudConfig


def configuration_status(config: CloudConfig | None = None) -> dict[str, dict[str, str]]:
    """Describe configured versus local services without making network calls."""
    cfg = config or CloudConfig.from_env()
    entries = {
        "storage": ("S3", cfg.storage_backend == "s3", bool(cfg.s3_bucket)),
        "database": ("RDS PostgreSQL", cfg.database_backend == "postgres", bool(cfg.database_url)),
        "ml": ("SageMaker", cfg.ml_backend == "sagemaker", bool(cfg.sagemaker_endpoint_name)),
        "iot": ("AWS IoT Core", cfg.iot_backend == "aws_iot", bool(cfg.iot_endpoint and cfg.aws_region)),
    }
    result = {}
    for key, (label, selected, ready) in entries.items():
        if not selected:
            status = "local"
        else:
            try:
                cfg.validate(key)
                status = "configured_not_probed" if ready else "configuration_error"
            except Exception:
                status = "configuration_error"
        result[key] = {"service": label, "status": status}
    return result


def probe_s3(config: CloudConfig | None = None) -> dict[str, str]:
    """Explicitly check configured S3 access; this performs a billable API request."""
    from backend.storage import get_storage
    cfg = (config or get_config(service="storage")).validate("storage")
    if cfg.storage_backend != "s3":
        return {"status": "local", "service": "S3"}
    try:
        store = get_storage(cfg)
        store.client.head_bucket(Bucket=cfg.s3_bucket)
        return {"status": "connected", "service": "S3"}
    except Exception as exc:
        code = str(getattr(exc, "response", {}).get("Error", {}).get("Code", ""))
        return {"status": "unavailable" if code not in {"AccessDenied", "403"} else "configuration_error",
                "service": "S3", "error_type": type(exc).__name__}
