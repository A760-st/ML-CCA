# 1. Lazy YOLO model loading

**Source:** [`ai/model_manager.py`](../../ai/model_manager.py), function `get_model` (lines 5–27).

```python
def get_model(model_path=None):
    path=Path(model_path) if model_path else Path(MODEL_PATH)
    if model_path and not path.exists():
        raise RuntimeError(f'Custom detector checkpoint is missing: {path}. Train and export a model before selecting it.')
    key=str(path.resolve()) if path.exists() else 'yolov8n.pt'
    if key in _models:return _models[key]
    try:
        import cv2  # noqa: F401 - fail early with an actionable OpenCV runtime error
    except Exception as exc:
        raise RuntimeError(f'OpenCV could not initialize its native runtime ({type(exc).__name__}: {exc}). Install the headless dependency from requirements.txt and reinstall the environment.') from exc
    try:
        from ultralytics import YOLO
    except Exception as exc:
        raise RuntimeError(f'Ultralytics or one of its native dependencies could not be imported ({type(exc).__name__}: {exc}). Verify requirements.txt is installed for this Python environment.') from exc
    checkpoint=str(path) if path.exists() else 'yolov8n.pt'
    try:
        model=YOLO(checkpoint)
    except (FileNotFoundError,PermissionError) as exc:
        raise RuntimeError(f'YOLO checkpoint is unavailable at {checkpoint}: {exc}') from exc
    except Exception as exc:
        raise RuntimeError(f'YOLO checkpoint initialization failed for {checkpoint} ({type(exc).__name__}: {exc}). Verify the weights are readable and compatible with the installed Ultralytics version.') from exc
    _models[key]=model
    return model
```

**Role:** Load the default or selected checkpoint on first use and retain it in a process-level cache. Missing custom weights, OpenCV failures, Ultralytics import failures, and checkpoint errors produce distinct messages. The function itself was inspected; CPU inference verification used the saved `models/yolov8n.pt` checkpoint.
