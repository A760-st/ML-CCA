# AI and ML methodology

## Product detection

The default detector is the existing YOLOv8n model pretrained on COCO. Its labels remain COCO labels; unknown categories are not renamed to warehouse SKUs. A custom warehouse detector can be selected only when `models/warehouse_detector.pt` exists. Otherwise the UI explicitly identifies the pretrained COCO model. Every detection is the result of actual CPU inference, and per-box confidence, class, bounding box, model name and inference time are recorded. A user must review and confirm any product creation from a detection.

The existing **AI Product Detection** page can load a bounded 64-image sample from the original SKU-110K validation split and evaluate the currently loaded model checkpoint. This is class-agnostic object localisation: every SKU-110K annotation and every model prediction is treated as the generic class `object`. The resulting precision, recall, F1 and mAP assess localisation only; they do not assess SKU recognition. See [the protocol and measured results](sku110k_evaluation.md). Dataset files remain local because the source dataset is restricted to academic/non-commercial use. The custom-data scripts below are separate optional training workflows.

## Detection dataset and training

Expected layout:

```text
data/custom_detection/
  images/train/  images/val/
  labels/train/  labels/val/
```

Every image has a same-stem `.txt` file. Each non-empty label row is `class_id x_center y_center width height`, with coordinates normalized to [0,1] and width/height greater than zero. Class IDs use the ordered class names passed to the preparation command.

```powershell
python scripts/prepare_detection_dataset.py data/custom_detection --names Box Bottle Electronics Clothing Packaging
python scripts/train_custom_detector.py --data data/custom_detection/dataset.yaml --epochs 30
python scripts/evaluate_custom_detector.py --weights runs/custom-detector/warehouse/weights/best.pt --data data/custom_detection/dataset.yaml
python scripts/export_custom_detector.py --weights runs/custom-detector/warehouse/weights/best.pt --format onnx
```

The trainer uses a small YOLO model, CPU execution, and zero data-loader workers for laptop compatibility. Inspect the validation output and class mapping before copying selected `.pt` weights to `models/warehouse_detector.pt`. The validator checks split files, normalized boxes and class IDs; it does not create example labels or claim model quality.

The existing image classification training utility remains in `scripts/train_custom_classifier.py`; classification weights are not interchangeable with the detector.

For the actual bounded SKU-110K run, evaluation date and checkpoint are shown on the AI page and persisted in `data/sku110k/evaluation_results.json` (local-only). The sample contains 64 validation images and 9,593 annotations; measured metrics and the exact run configuration are recorded in [the protocol report](sku110k_evaluation.md).

## Route experiment methodology

`robotics/experiments.py` samples product locations reproducibly with a fixed seed and evaluates identical stops and static obstacles under sequential A*, nearest-neighbour plus A*, and exhaustive A* stop-order search (when stop count is at most six). The experiment does not change stock or create orders. Times are simulated estimates: one second per grid cell plus 0.75 seconds per pick location. A simple two-robot FIFO assignment estimates idle time. These values are local model outputs, not measurements from a real warehouse.
