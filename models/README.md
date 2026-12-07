# Model weights

`yolov8n.pt` is not bundled. The `ultralytics` package lazily downloads the official pretrained YOLOv8n COCO weights on first inference when network access is available. To download explicitly, use `python scripts/download_model.py`. The target location is `models/yolov8n.pt`.

If model loading fails, the app remains usable for warehouse, inventory, orders, route planning, and simulation. It displays an error instead of returning synthetic detections. The built-in model is general COCO detection, not a trained SKU classifier. Review Ultralytics licensing for your use case.
