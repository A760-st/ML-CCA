from pathlib import Path
BASE_DIR=Path(__file__).resolve().parent
DATA_DIR=BASE_DIR/'data'
DB_PATH=DATA_DIR/'smartfulfill.db'
MODEL_DIR=BASE_DIR/'models'
MODEL_PATH=MODEL_DIR/'yolov8n.pt'
CUSTOM_DETECTOR_PATH=MODEL_DIR/'warehouse_detector.pt'
MAX_IMAGE_BYTES=10*1024*1024
GRID_ROWS=14
GRID_COLS=20
