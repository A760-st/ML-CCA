"""Bounded loader for 64 genuine SKU-110K validation samples.

Images are fetched individually from the Hugging Face viewer for the official
authors' validation split; this avoids downloading the 13.6 GB source archive.
Original absolute-pixel COCO xywh boxes and one-class labels are preserved in
JSON sidecars. Use is restricted to academic/non-commercial purposes.
"""
from __future__ import annotations
import json
import os
from pathlib import Path
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from PIL import Image, UnidentifiedImageError

DATASET_ID='SKU-110K'
HF_DATASET='finedet/sku110k'
HF_SOURCE='https://huggingface.co/datasets/finedet/sku110k'
AUTHORS_SOURCE='https://github.com/eg4000/SKU110K_CVPR19'
ROWS_API='https://datasets-server.huggingface.co/rows?dataset=finedet%2Fsku110k&config=default&split=validation&offset={offset}&length={length}'
DEFAULT_COUNT=64
MAX_COUNT=100
MAX_IMAGE_BYTES=20*1024*1024
MAX_TOTAL_BYTES=256*1024*1024
USER_AGENT='SmartFulfillAI/2.0 academic SKU-110K sample loader'

def image_dir(root:Path):return Path(root)/'images'/'validation'
def annotation_dir(root:Path):return Path(root)/'annotations'/'validation'
def manifest_path(root:Path):return Path(root)/'dataset_manifest.json'
def result_path(root:Path):return Path(root)/'evaluation_results.json'

def _valid_boxes(boxes,width,height):
    if not isinstance(boxes,list) or not boxes:raise ValueError('Image has no SKU-110K object boxes.')
    cleaned=[]
    for box in boxes:
        if not isinstance(box,(list,tuple)) or len(box)!=4:raise ValueError('A bounding box must contain x, y, width, height.')
        x,y,w,h=map(float,box)
        if not all(map(lambda v: v==v and abs(v)!=float('inf'),(x,y,w,h))):raise ValueError('Bounding box contains a non-finite value.')
        if x<0 or y<0 or w<=0 or h<=0 or x+w>width+1 or y+h>height+1:raise ValueError('Bounding box lies outside its image or has invalid size.')
        cleaned.append([x,y,w,h])
    return cleaned

def validate_local_dataset(root:Path):
    root=Path(root);manifest=manifest_path(root)
    if not manifest.is_file():raise ValueError('SKU-110K sample dataset is not loaded.')
    meta=json.loads(manifest.read_text(encoding='utf-8'))
    if meta.get('dataset')!=DATASET_ID or meta.get('split')!='validation':raise ValueError('Dataset manifest is not a SKU-110K validation subset.')
    files=sorted(image_dir(root).glob('*.jpg'))
    if len(files)!=int(meta.get('image_count',-1)):raise ValueError('Dataset image count does not match its manifest.')
    total_boxes=0
    for path in files:
        ann_path=annotation_dir(root)/(path.stem+'.json')
        if not ann_path.is_file():raise ValueError(f'Missing annotation for {path.name}.')
        try:
            with Image.open(path) as im:im.verify()
            with Image.open(path) as im:width,height=im.size
        except (UnidentifiedImageError,OSError) as exc:raise ValueError(f'Corrupt or unreadable image: {path.name}.') from exc
        ann=json.loads(ann_path.read_text(encoding='utf-8'))
        if ann.get('class_name')!='object' or ann.get('width')!=width or ann.get('height')!=height:raise ValueError(f'Annotation metadata mismatch for {path.name}.')
        boxes=_valid_boxes(ann.get('boxes_xywh'),width,height)
        total_boxes+=len(boxes)
    if total_boxes!=int(meta.get('annotation_count',-1)):raise ValueError('Annotation count does not match the dataset manifest.')
    return {**meta,'image_count':len(files),'annotation_count':total_boxes,'ready':True}

def dataset_status(root:Path):
    root=Path(root)
    if not manifest_path(root).is_file():return {'dataset':DATASET_ID,'ready':False,'status':'Not loaded','image_count':0,'annotation_count':0,'class_name':'object','split':'validation'}
    try:return {**validate_local_dataset(root),'status':'Ready'}
    except Exception as exc:return {'dataset':DATASET_ID,'ready':False,'status':f'Incomplete or invalid: {exc}','image_count':0,'annotation_count':0,'class_name':'object','split':'validation'}

def import_dataset_from_storage(storage, prefix: str, destination: Path, progress=None):
    """Import a manifest-verified dataset prefix from local/S3 storage.

    The import is staged in a sibling directory and only published after full
    image/annotation validation. An existing destination is never overwritten.
    """
    import shutil
    import tempfile
    prefix = str(prefix).strip().strip("/")
    if not prefix or any(part in (".", "..") for part in prefix.replace("\\", "/").split("/")):
        raise ValueError("Provide a safe, non-empty dataset object prefix.")
    destination = Path(destination)
    if destination.exists():
        try:
            return validate_local_dataset(destination)
        except Exception as exc:
            raise FileExistsError("Dataset import destination already exists and is invalid; it was preserved.") from exc
    parent = destination.parent
    parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=f".{destination.name}.import-", dir=parent))
    try:
        storage.download_file(f"{prefix}/dataset_manifest.json", stage / "dataset_manifest.json")
        manifest = json.loads((stage / "dataset_manifest.json").read_text(encoding="utf-8"))
        if manifest.get("dataset") != DATASET_ID or manifest.get("split") != "validation":
            raise ValueError("Storage prefix does not contain a SKU-110K validation manifest.")
        count = int(manifest.get("image_count", 0))
        if not 1 <= count <= MAX_COUNT:
            raise ValueError(f"Manifest image_count must be between 1 and {MAX_COUNT}.")
        objects = storage.list(prefix)
        image_names = sorted({Path(o.key).stem for o in objects
                              if o.key.startswith(prefix + "/images/validation/") and o.key.endswith(".jpg")})
        if len(image_names) != count:
            raise ValueError(f"Manifest declares {count} images but storage contains {len(image_names)} validation images.")
        (stage / "images" / "validation").mkdir(parents=True)
        (stage / "annotations" / "validation").mkdir(parents=True)
        for idx, name in enumerate(image_names, 1):
            for folder, suffix in (("images/validation", ".jpg"), ("annotations/validation", ".json")):
                key = f"{prefix}/{folder}/{name}{suffix}"
                storage.download_file(key, stage / folder / f"{name}{suffix}")
            if progress:
                progress(idx, count, f"Imported {idx} of {count} images and annotation sidecars.")
        validate_local_dataset(stage)
        os.replace(stage, destination)
        return validate_local_dataset(destination)
    except Exception:
        shutil.rmtree(stage, ignore_errors=True)
        raise

def _fetch_json(url):
    req=Request(url,headers={'User-Agent':USER_AGENT,'Accept':'application/json'})
    with urlopen(req,timeout=45) as response:
        if response.status!=200:raise RuntimeError(f'Dataset service returned HTTP {response.status}.')
        return json.loads(response.read())

def _download_image(url,target,total_bytes):
    req=Request(url,headers={'User-Agent':USER_AGENT})
    tmp=target.with_suffix(target.suffix+'.part');count=0
    try:
        with urlopen(req,timeout=60) as response,open(tmp,'wb') as out:
            length=int(response.headers.get('Content-Length') or 0)
            if length>MAX_IMAGE_BYTES:raise ValueError(f'Image exceeds {MAX_IMAGE_BYTES//(1024*1024)} MB safety limit.')
            while True:
                chunk=response.read(64*1024)
                if not chunk:break
                count+=len(chunk)
                if count>MAX_IMAGE_BYTES or total_bytes+count>MAX_TOTAL_BYTES:raise ValueError('Dataset sample exceeded the bounded download size limit.')
                out.write(chunk)
        with Image.open(tmp) as im:im.verify()
        os.replace(tmp,target)
    except Exception:
        tmp.unlink(missing_ok=True);raise
    return count

def load_sample_dataset(root:Path,count=DEFAULT_COUNT,progress=None):
    root=Path(root);count=max(1,min(int(count),MAX_COUNT))
    if manifest_path(root).is_file():
        try:
            current=validate_local_dataset(root)
            if current['image_count']>=count:return current
        except Exception:pass
    image_dir(root).mkdir(parents=True,exist_ok=True);annotation_dir(root).mkdir(parents=True,exist_ok=True)
    # Candidate rows are a deterministic slice of the source validation split;
    # fetch at most twice the desired count if corrupt source images are skipped.
    max_candidates=min(200,count*2);downloaded_bytes=0;accepted=[];attempted=0;errors=[]
    existing={p.stem for p in image_dir(root).glob('*.jpg')}
    batch_size=20
    while len(accepted)<count and attempted<max_candidates:
        length=min(batch_size,max_candidates-attempted)
        url=ROWS_API.format(offset=attempted,length=length)
        try:rows=_fetch_json(url).get('rows',[])
        except (HTTPError,URLError,TimeoutError,ValueError) as exc:raise RuntimeError(f'Could not retrieve SKU-110K validation annotations: {exc}') from exc
        if not rows:break
        for entry in rows:
            if len(accepted)>=count:break
            row=entry.get('row',{});index=int(entry.get('row_idx',attempted));attempted+=1
            name=f'sku110k_val_{index:06d}';image_path=image_dir(root)/(name+'.jpg');ann_path=annotation_dir(root)/(name+'.json')
            if image_path.is_file() and ann_path.is_file():
                try:
                    meta=json.loads(ann_path.read_text(encoding='utf-8'))
                    with Image.open(image_path) as im:im.verify()
                    accepted.append(name);continue
                except Exception:pass
            image_obj=row.get('image') or {};src=image_obj.get('src');width=int(row.get('width') or image_obj.get('width') or 0);height=int(row.get('height') or image_obj.get('height') or 0)
            objects=row.get('objects') or {};boxes=objects.get('bbox') or [];categories=objects.get('category') or []
            try:
                if not src or width<=0 or height<=0:raise ValueError('Missing image URL or dimensions.')
                boxes=_valid_boxes(boxes,width,height)
                if len(categories)!=len(boxes) or any(int(c)!=0 for c in categories):raise ValueError('Expected original single-class object labels for every box.')
                used=_download_image(src,image_path,downloaded_bytes);downloaded_bytes+=used
                with Image.open(image_path) as im:
                    if im.size!=(width,height):raise ValueError(f'Image size {im.size} does not match annotated size {(width,height)}.')
                ann={'dataset':DATASET_ID,'split':'validation','source_row':index,'class_name':'object','width':width,'height':height,'boxes_xywh':boxes}
                ann_tmp=ann_path.with_suffix('.json.part');ann_tmp.write_text(json.dumps(ann,separators=(',',':')),encoding='utf-8');os.replace(ann_tmp,ann_path)
                accepted.append(name)
            except Exception as exc:
                image_path.unlink(missing_ok=True);errors.append(f'validation row {index}: {exc}')
            if progress:progress(min(len(accepted),count),count,f'Downloaded and verified {len(accepted)} of {count} labelled validation images ({downloaded_bytes/1024/1024:.1f} MB).')
            if attempted>=max_candidates:break
    if len(accepted)<count:raise RuntimeError(f'Only {len(accepted)} valid labelled images could be loaded; requested {count}. '+('; '.join(errors[:3]) if errors else 'The source split ended early.'))
    # Keep a deterministic subset and remove only files created by this service
    # that lie outside the selected validation window; never touch other paths.
    selected=set(sorted(accepted)[:count])
    for p in image_dir(root).glob('sku110k_val_*.jpg'):
        if p.stem not in selected:p.unlink(missing_ok=True);annotation_dir(root).joinpath(p.stem+'.json').unlink(missing_ok=True)
    annotation_count=0
    for name in selected:annotation_count+=len(json.loads((annotation_dir(root)/(name+'.json')).read_text(encoding='utf-8'))['boxes_xywh'])
    manifest={'dataset':DATASET_ID,'display_name':'SKU-110K retail object detection dataset','source':HF_DATASET,'source_url':HF_SOURCE,'authors_source_url':AUTHORS_SOURCE,'split':'validation','class_name':'object','class_count':1,'image_count':count,'annotation_count':annotation_count,'license':'Academic and non-commercial use only; attribution required.','citation':'Goldman et al., “Precise Detection in Densely Packed Scenes,” CVPR 2019.','loaded_at':time.strftime('%Y-%m-%dT%H:%M:%S%z')}
    tmp=manifest_path(root).with_suffix('.json.part');tmp.write_text(json.dumps(manifest,indent=2),encoding='utf-8');os.replace(tmp,manifest_path(root))
    if progress:progress(count,count,f'Validated {count} labelled validation images and {annotation_count:,} annotations.')
    return validate_local_dataset(root)
