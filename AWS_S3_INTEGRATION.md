# S3 integration

`backend/storage.py` provides `LocalStorage` and `S3Storage` behind the same
small API: `upload_file`, `upload_stream`, `download_file`, `exists`, `head`,
and `list`. `get_storage()` selects the adapter from `STORAGE_BACKEND` and
defaults to local disk. Local objects are stored under `data/objects/`; keys
are relative and cannot escape that directory. S3 uses the standard boto3
credential provider chain, configured region, and standard transient retries.

Use a private bucket with Block Public Access enabled, encryption at rest, and
an EC2 instance profile scoped to only the needed bucket/prefix actions. Do not
grant public ACLs. Example prefixes: `smartfulfill/product-images/`,
`smartfulfill/detection-results/`, `smartfulfill/datasets/detection/`,
`smartfulfill/datasets/evaluation/`, `smartfulfill/models/`,
`smartfulfill/experiments/`, and `smartfulfill/reports/`.

The configured size limit defaults to 50 MiB (`MAX_CLOUD_UPLOAD_BYTES`). File
transfers use bounded SDK/file transfer operations, not whole-object buffering.
Stream uploads require a seekable stream with known size. AWS SDK retries are
enabled for transient requests. A 404 is distinguished from access denial;
permission and service errors are surfaced instead of reported as missing.
S3 support is optional (`requirements-cloud.txt`), and local operation does not
import boto3 or need AWS credentials.

Automated tests use a fake S3 client, not an AWS account. Actual AWS upload,
download, bucket policy, encryption, and IAM behavior have not been verified.
The AI Product Detection page has an explicit button to store the currently
selected upload/camera image using the configured adapter. It never uploads
automatically. The same page can import a versioned, labeled SKU-110K dataset
prefix; it validates the manifest, images, and annotation sidecars into a
separate local cache before enabling evaluation. Existing local data is
preserved.
