# AI/ML implementation

## Model and role

The default model is Ultralytics YOLOv8n pretrained on COCO. It detects COCO object categories; it is not trained to recognize warehouse SKUs. A separate optional custom detection checkpoint can be selected when `models/warehouse_detector.pt` exists. The app does not replace model output with mock detections.

## Image-to-detection pipeline

1. The existing AI Product Detection page accepts JPG/JPEG/PNG upload or browser camera input (maximum 10 MB).
2. `ai.image_processor.read_image` verifies the bytes decode and converts the image to RGB.
3. `ai.model_manager.get_model` lazily initializes the default or custom checkpoint and caches successful model objects. Dependency and model errors are surfaced with contextual messages.
4. `ai.detector._detect_local` invokes `model.predict` with CPU device, 640-pixel image size, selected confidence floor, and quiet output.
5. Each returned detection includes a trained class label, mapped category, confidence in [0,1], and integer `[x1,y1,x2,y2]` box. The result image is annotated by Ultralytics. Successful detections are persisted to history.
6. A user can review a detection and explicitly submit a product form; prediction alone does not create inventory.

## Genuine inference verification for this package

The documented local checkpoint `models/yolov8n.pt` (about 6.55 MB) loaded using the project Python 3.11 environment and performed CPU inference on a real existing SKU-110K validation image `sku110k_val_000000.jpg`. The app returned **23 detections** in the UI; repeated run times varied (about 2.6–6.5 seconds including warm/cold state and local rendering). These are observations from a single image and are not a performance benchmark. The screen capture contains many overlapping annotation labels due to dense packaging; no visual quality claim is made.

## SKU-110K evaluation

The AI Product Detection screen includes a bounded loader for 64 labeled images from the original validation split; it avoids the full archive. SKU-110K has a generic `object` class. Evaluation is class-agnostic localization: predicted COCO classes are ignored, one-to-one matching uses IoU, and AP uses confidence-ranked predictions over specified thresholds. Metrics are not SKU-recognition measures. Dataset licensing is academic/non-commercial; cite Goldman et al., CVPR 2019, and obtain separate permission for commercial use.

The repository's prior recorded evaluation is 64 images, 9,593 annotations on CPU with local `yolov8n.pt`; metrics are precision 86.76%, recall 3.83%, F1 7.33%, mAP@0.5 28.02%, mAP@0.5:0.95 12.28%, and 649.2 ms/image. Those are recorded historical outputs from the explicitly described evaluation protocol, not the one-image inference measurement above. See [`sku110k_evaluation.md`](sku110k_evaluation.md).

## CPU and dependency decisions

`requirements.txt` selects `opencv-python-headless` for server use and Ultralytics 8.3.185. Model inference explicitly uses CPU and 640 px. Verification observed OpenCV 4.14.0 and Ultralytics 8.3.185 in `.venv`; the current checkpoint succeeded. The 10 MB image cap limits input size. The app avoids GPU-only inference assumptions.

## Limitations and potential improvements

- COCO labels do not identify product SKUs, variants, or shelf stock counts.
- Small or occluded items in dense shelves may be missed or have overlapping annotations.
- A single sample inference is not enough to estimate latency or detection quality.
- The optional custom detector needs independently labeled warehouse images and a held-out validation split.
- Future evaluation could report class-specific metrics only after an appropriately labeled and licensed dataset/model is chosen; confidence threshold selection should use validation data, with final measurements on a held-out set.
