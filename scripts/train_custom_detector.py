"""Fine-tune a small YOLO detector on validated warehouse SKU annotations (CPU)."""
import argparse
from pathlib import Path
from ultralytics import YOLO

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--data',type=Path,default=Path('data/custom_detection/dataset.yaml'));p.add_argument('--weights',default='yolov8n.pt');p.add_argument('--epochs',type=int,default=30);p.add_argument('--imgsz',type=int,default=640);p.add_argument('--output',type=Path,default=Path('runs/custom-detector'));a=p.parse_args()
    if not a.data.is_file():p.error(f'Run prepare_detection_dataset.py first; dataset config missing: {a.data}')
    model=YOLO(a.weights);result=model.train(data=str(a.data),epochs=a.epochs,imgsz=a.imgsz,device='cpu',workers=0,project=str(a.output),name='warehouse',exist_ok=True)
    best=Path(result.save_dir)/'weights'/'best.pt';print(f'Training complete: {best}')
    print('Review validation metrics and copy the chosen weights to models/warehouse_detector.pt to enable the custom model in the app.')
if __name__=='__main__':main()
