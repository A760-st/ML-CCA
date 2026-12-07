"""Export a trained YOLO detector to ONNX or another Ultralytics format."""
import argparse
from pathlib import Path
from ultralytics import YOLO

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--weights',type=Path,default=Path('models/warehouse_detector.pt'));p.add_argument('--format',choices=['onnx','openvino','torchscript'],default='onnx');a=p.parse_args()
    if not a.weights.is_file():p.error(f'Weights not found: {a.weights}')
    print(YOLO(str(a.weights)).export(format=a.format,device='cpu'))
if __name__=='__main__':main()
