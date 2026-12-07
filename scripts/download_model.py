from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from config import MODEL_PATH
try:
    from ultralytics import YOLO
    MODEL_PATH.parent.mkdir(parents=True,exist_ok=True)
    model=YOLO('yolov8n.pt'); model.save(str(MODEL_PATH)); print(f'Model saved at {MODEL_PATH}')
except Exception as exc:
    print('Model download failed; the app still works in simulation/demo mode. '+str(exc));raise SystemExit(1)
