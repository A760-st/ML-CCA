# AI and ML methodology

## Product detection

The default detector is the existing YOLOv8n model pretrained on COCO. Its labels remain COCO labels; unknown categories are not renamed to warehouse SKUs. A custom warehouse detector can be selected only when `models/warehouse_detector.pt` exists. Otherwise the UI explicitly identifies the pretrained COCO model. Every detection is the result of actual CPU inference, and per-box confidence, class, bounding box, model name and inference time are recorded. A user must review and confirm any product creation from a detection.

No labelled warehouse evaluation set is bundled. Therefore the project does not claim precision, recall, F1, or mAP results. The scripts below report metrics only when run against an actual labelled dataset.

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

## Route experiment methodology

`robotics/experiments.py` samples product locations reproducibly with a fixed seed and evaluates identical stops and static obstacles under sequential A*, nearest-neighbour plus A*, and exhaustive A* stop-order search (when stop count is at most six). The experiment does not change stock or create orders. Times are simulated estimates: one second per grid cell plus 0.75 seconds per pick location. A simple two-robot FIFO assignment estimates idle time. These values are local model outputs, not measurements from a real warehouse.
