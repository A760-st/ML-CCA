"""Validate YOLO detection data and write a dataset.yaml.

Input layout: images/{train,val} and labels/{train,val}. Each label is
`class_id x_center y_center width height` with normalized coordinates.
No images or labels are invented by this script.
"""
from __future__ import annotations
import argparse
from pathlib import Path
import yaml

EXTENSIONS={'.jpg','.jpeg','.png','.bmp','.webp'}

def validate_dataset(root:Path,names:list[str]):
    errors=[];counts={}
    if not names or len(set(names))!=len(names):errors.append('Class names must be non-empty and unique.')
    for split in ('train','val'):
        image_dir=root/'images'/split;label_dir=root/'labels'/split
        images=sorted(p for p in image_dir.glob('*') if p.is_file() and p.suffix.lower() in EXTENSIONS) if image_dir.is_dir() else []
        if not images:errors.append(f'Missing images for {split} split: {image_dir}')
        count=0
        for image in images:
            label=label_dir/(image.stem+'.txt')
            if not label.is_file():errors.append(f'Missing label file: {label}');continue
            for line_no,line in enumerate(label.read_text(encoding='utf-8').splitlines(),1):
                if not line.strip():continue
                parts=line.split()
                try:
                    if len(parts)!=5:raise ValueError('expected five values')
                    cls=int(parts[0]);values=[float(v) for v in parts[1:]]
                    if not 0<=cls<len(names):raise ValueError('class ID out of range')
                    if any(not 0<=v<=1 for v in values) or values[2]==0 or values[3]==0:raise ValueError('box values must be normalized; width and height must be positive')
                except Exception as exc:errors.append(f'{label}:{line_no}: {exc}')
                count+=1
        counts[split]={'images':len(images),'boxes':count}
    if errors:raise ValueError('\n'.join(errors))
    return counts

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('dataset',type=Path);p.add_argument('--names',nargs='+',required=True,help='Class labels in class ID order');a=p.parse_args()
    try:
        counts=validate_dataset(a.dataset,a.names)
        out={'path':str(a.dataset.resolve()),'train':'images/train','val':'images/val','names':dict(enumerate(a.names))}
        target=a.dataset/'dataset.yaml';target.write_text(yaml.safe_dump(out,sort_keys=False),encoding='utf-8')
        print(f'Validated dataset: {counts}; wrote {target}')
    except Exception as exc:raise SystemExit(f'Dataset validation failed: {exc}') from exc
if __name__=='__main__':main()
