"""Evaluate an exported custom detector using a labelled YOLO dataset."""
import argparse
from pathlib import Path
from ultralytics import YOLO

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--weights',type=Path,default=Path('models/warehouse_detector.pt'));p.add_argument('--data',type=Path,default=Path('data/custom_detection/dataset.yaml'));a=p.parse_args()
    if not a.weights.is_file():p.error(f'Weights not found: {a.weights}')
    if not a.data.is_file():p.error(f'Dataset config not found: {a.data}')
    metrics=YOLO(str(a.weights)).val(data=str(a.data),device='cpu')
    print(f'precision={metrics.box.mp:.6f} recall={metrics.box.mr:.6f} mAP50={metrics.box.map50:.6f} mAP50-95={metrics.box.map:.6f}')
if __name__=='__main__':main()
