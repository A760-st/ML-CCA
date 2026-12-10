# SageMaker integration

backend/sagemaker_adapter.py provides opt-in SageMaker training-job submission,
training status and artifact lookup, JSON endpoint inference, and a common
local-fallback wrapper. The adapter is inert until explicitly constructed and
called. It never creates an endpoint or training job during application
startup.

The training workflow validates a local SKU-110K manifest plus every image and
box annotation, uploads each file through the configured S3 adapter, imports
the uploaded objects into a temporary directory, and validates the remote copy
before producing a VerifiedTrainingDataset token. Training request creation
requires that token, a caller-owned ECR container, role ARN, S3 output prefix,
a job name starting with smartfulfill-, one of a short CPU instance allowlist,
and a four-hour maximum runtime. The
container must understand the SKU-110K manifest and JSON box sidecars; no
training container was supplied or built in this project.

Training starts only through SageMakerAdapter.start_training(...) after the
caller explicitly supplies the prepared dataset. The method does not promote
weights. The operator must review training status, retrieve the S3 model
artifact, evaluate it on a held-out labeled split, record the actual metrics
and dataset/checkpoint version, then explicitly approve any model promotion.
The helper functions save a versioned model manifest with dataset hash,
artifact URI, job identifier, and actual evaluation record; explicit approval
changes only that manifest and never swaps the application checkpoint.
A configured endpoint can be invoked using bounded JSON input and output sizes,
short timeouts, and no inference retries. Call infer_with_local_fallback to
retain CPU inference when cloud invocation fails.

The endpoint request/response contract used by the existing detector is JSON:
the request contains image_base64, image_width, image_height, and confidence;
the response contains a detections array of class, confidence, and xyxy box
values in the submitted image coordinate space. A custom serving container
must implement this contract.

Do not set SAGEMAKER_ENDPOINT_NAME until an endpoint already exists and the
caller intends to incur its cost. Endpoints are not provisioned or deleted by
this code. For explicit setup, select the approved model artifact in the AWS
SageMaker console, create an endpoint configuration with an intentionally
chosen CPU instance, review the regional hourly charge, then create the
endpoint and set its name in the protected environment. To stop charges, use
the SageMaker console endpoint action to delete the endpoint, then review and
remove its endpoint configuration and model if no longer required. Deleting
only the endpoint leaves those supporting resources behind.

Cloud SDK calls are mocked in unit tests. No dataset was uploaded to AWS, no
training job was submitted, and no endpoint was invoked. User data stays local
until the explicit upload helper is called.
