"""Prepare/train an optional YOLOv8n-cls classifier from a folder of labelled images.

Expected input layout: input_dir/class_name/image.jpg. This is separate from the
pretrained COCO detector and must be trained/evaluated on the user's labelled data.
"""
from __future__ import annotations
import argparse
import random
import shutil
import sys
from pathlib import Path

EXTENSIONS={'.jpg','.jpeg','.png'}

def prepare_dataset(source: Path, destination: Path, val_fraction: float=0.2, seed: int=17) -> int:
    if not 0.05 <= val_fraction <= 0.5:
        raise ValueError('Validation fraction must be between 0.05 and 0.5.')
    classes=sorted(p for p in source.iterdir() if p.is_dir())
    if not classes: raise ValueError('Expected one subfolder per class, containing labelled images.')
    rng=random.Random(seed); count=0
    for cls in classes:
        images=[p for p in cls.iterdir() if p.is_file() and p.suffix.lower() in EXTENSIONS]
        if len(images)<2: raise ValueError(f'Class {cls.name!r} needs at least two images for train/validation split.')
        rng.shuffle(images); n_val=max(1,round(len(images)*val_fraction)); n_val=min(n_val,len(images)-1)
        for split,chosen in [('train',images[n_val:]),('val',images[:n_val])]:
            out=destination/split/cls.name;out.mkdir(parents=True,exist_ok=True)
            for image in chosen:
                target=out/image.name
                if target.exists(): target=out/f'{image.stem}_{count}{image.suffix.lower()}'
                shutil.copy2(image,target);count+=1
    return count

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image_folders',type=Path,help='Folder containing class-name subfolders')
    parser.add_argument('--output',type=Path,default=Path('data/custom_classifier'))
    parser.add_argument('--epochs',type=int,default=10)
    args=parser.parse_args()
    if not args.image_folders.is_dir(): parser.error('Input directory does not exist.')
    try:
        count=prepare_dataset(args.image_folders,args.output)
        print(f'Prepared {count} images under {args.output}. Training YOLOv8n-cls on CPU…')
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
        from ultralytics import YOLO
        model=YOLO('yolov8n-cls.pt')
        model.train(data=str(args.output.resolve()),epochs=args.epochs,imgsz=160,device='cpu',workers=0,project='runs/custom-classifier',name='warehouse',exist_ok=True)
        print('Training complete. This classifier is separate from the app\'s COCO detector; evaluate on held-out labelled data before use.')
    except Exception as exc:
        raise SystemExit(f'Custom classifier workflow failed: {exc}') from exc

if __name__=='__main__': main()
