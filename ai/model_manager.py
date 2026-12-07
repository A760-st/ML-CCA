from pathlib import Path
from config import MODEL_PATH
_models={}

def get_model(model_path=None):
    path=Path(model_path) if model_path else Path(MODEL_PATH)
    if model_path and not path.exists():
        raise RuntimeError(f'Custom warehouse detector not found at {path}. Train and export a model before selecting it.')
    key=str(path.resolve()) if path.exists() else 'yolov8n.pt'
    if key in _models:return _models[key]
    try:
        from ultralytics import YOLO
        model=YOLO(str(path) if path.exists() else 'yolov8n.pt')
        _models[key]=model
        return model
    except Exception as exc:raise RuntimeError(f'YOLO model could not be loaded. Detection is unavailable; the rest of the application remains usable. Details: {exc}') from exc
