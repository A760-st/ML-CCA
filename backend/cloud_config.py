"""Independent, environment-based selectors for optional cloud services.

Local mode is the default. Secret values are excluded from repr and status
output. Cloud SDKs are imported only by the selected adapter.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import os


class ConfigurationError(ValueError):
    """An enabled adapter is missing or has invalid configuration."""


@dataclass(frozen=True)
class CloudConfig:
    app_env: str = "local"
    storage_backend: str = "local"
    database_backend: str = "sqlite"
    ml_backend: str = "local"
    iot_backend: str = "simulation"
    aws_region: str = ""
    s3_bucket: str = ""
    database_url: str = field(default="", repr=False)
    sagemaker_endpoint_name: str = ""
    iot_endpoint: str = ""
    max_upload_bytes: int = 50 * 1024 * 1024
    ml_local_fallback: bool = True
    postgres_cutover_validated: bool = False

    @classmethod
    def from_env(cls, environ=None) -> "CloudConfig":
        env = os.environ if environ is None else environ
        try:
            limit = int(env.get("MAX_CLOUD_UPLOAD_BYTES", str(50 * 1024 * 1024)))
        except (TypeError, ValueError):
            # Store invalid optional storage configuration so database/ML/IoT
            # remain independently usable; storage validation reports it.
            limit = 0
        fallback_value = env.get("ML_LOCAL_FALLBACK", "true").strip().lower()
        if fallback_value not in {"true", "false", "1", "0", "yes", "no"}:
            raise ConfigurationError("ML_LOCAL_FALLBACK must be a boolean value.")
        cutover_value = env.get("POSTGRES_CUTOVER_VALIDATED", "false").strip().lower()
        if cutover_value not in {"true", "false", "1", "0", "yes", "no"}:
            cutover_value = "false"
        return cls(
            app_env=env.get("APP_ENV", "local").strip().lower(),
            storage_backend=env.get("STORAGE_BACKEND", "local").strip().lower(),
            database_backend=env.get("DATABASE_BACKEND", "sqlite").strip().lower(),
            ml_backend=env.get("ML_BACKEND", "local").strip().lower(),
            iot_backend=env.get("IOT_BACKEND", "simulation").strip().lower(),
            aws_region=env.get("AWS_REGION", "").strip(),
            s3_bucket=env.get("S3_BUCKET", "").strip(),
            database_url=env.get("DATABASE_URL", "").strip(),
            sagemaker_endpoint_name=env.get("SAGEMAKER_ENDPOINT_NAME", "").strip(),
            iot_endpoint=env.get("IOT_ENDPOINT", "").strip(),
            max_upload_bytes=limit,
            ml_local_fallback=fallback_value in {"true", "1", "yes"},
            postgres_cutover_validated=cutover_value in {"true", "1", "yes"},
        )

    def validate(self, service: str | None = None) -> "CloudConfig":
        choices = {
            "app_env": ({"local", "aws"}, self.app_env),
            "storage_backend": ({"local", "s3"}, self.storage_backend),
            "database_backend": ({"sqlite", "postgres"}, self.database_backend),
            "ml_backend": ({"local", "sagemaker"}, self.ml_backend),
            "iot_backend": ({"simulation", "aws_iot"}, self.iot_backend),
        }
        selected_names = list(choices) if service is None else {
            "storage": ["storage_backend"], "database": ["database_backend"],
            "ml": ["ml_backend"], "iot": ["iot_backend"],
        }.get(service)
        if selected_names is None:
            raise ConfigurationError("Unknown configuration service selector.")
        if self.app_env not in {"local", "aws"}:
            raise ConfigurationError("APP_ENV must be local or aws.")
        for name in selected_names:
            allowed, value = choices[name]
            if value not in allowed:
                raise ConfigurationError(f"{name.upper()} must be one of: {', '.join(sorted(allowed))}.")
        if service in (None, "storage") and self.max_upload_bytes <= 0:
            raise ConfigurationError("MAX_CLOUD_UPLOAD_BYTES must be a positive integer.")
        if service in (None, "storage") and self.storage_backend == "s3" and not self.s3_bucket:
            raise ConfigurationError("S3_BUCKET is required when STORAGE_BACKEND=s3.")
        if service in (None, "database") and self.database_backend == "postgres" and not self.database_url:
            raise ConfigurationError("DATABASE_URL is required when DATABASE_BACKEND=postgres.")
        if service in (None, "database") and self.database_backend == "postgres" and not self.postgres_cutover_validated:
            raise ConfigurationError("PostgreSQL remains disabled until POSTGRES_CUTOVER_VALIDATED=true after a reviewed migration and verification.")
        if service in (None, "iot") and self.iot_backend == "aws_iot" and (not self.iot_endpoint or not self.aws_region):
            raise ConfigurationError("IOT_ENDPOINT and AWS_REGION are required when IOT_BACKEND=aws_iot.")
        return self

    def service_status(self) -> dict[str, str]:
        """Return non-sensitive configuration readiness, never credentials."""
        return {
            "storage": "configured" if self.storage_backend == "s3" and self.s3_bucket else "local",
            "database": "configured" if self.database_backend == "postgres" and self.database_url else "local",
            "ml": "configured" if self.ml_backend == "sagemaker" and self.sagemaker_endpoint_name else "local",
            "iot": "configured" if self.iot_backend == "aws_iot" and self.iot_endpoint else "simulation",
        }


def get_config(environ=None, service: str | None = None) -> CloudConfig:
    return CloudConfig.from_env(environ).validate(service)
