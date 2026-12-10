"""Single-class, class-agnostic detection evaluation for SKU-110K."""
from __future__ import annotations
from datetime import datetime,timezone
import json
from pathlib import Path
import time
import numpy as np
from PIL import Image
from config import MODEL_PATH
from ai.model_manager import get_model
from ai.sku110k_dataset import validate_local_dataset,result_path
from backend.cloud_config import get_config

IOU_THRESHOLDS=tuple(round(0.50+i*0.05,2) for i in range(10))

def box_iou(box,boxes):
    """IoU for xyxy boxes, with safe empty input handling."""
    boxes=np.asarray(boxes,dtype=float).reshape((-1,4))
    if len(boxes)==0:return np.zeros(0,dtype=float)
    a=np.asarray(box,dtype=float);ix1=np.maximum(a[0],boxes[:,0]);iy1=np.maximum(a[1],boxes[:,1]);ix2=np.minimum(a[2],boxes[:,2]);iy2=np.minimum(a[3],boxes[:,3])
    inter=np.maximum(0,ix2-ix1)*np.maximum(0,iy2-iy1);area_a=max(0,a[2]-a[0])*max(0,a[3]-a[1]);area_b=np.maximum(0,boxes[:,2]-boxes[:,0])*np.maximum(0,boxes[:,3]-boxes[:,1]);union=area_a+area_b-inter
    return np.divide(inter,union,out=np.zeros_like(inter),where=union>0)

def _ap_101(scores,records,iou_threshold):
    total_gt=sum(len(r['ground_truth']) for r in records)
    if total_gt==0:return 0.0
    predictions=[]
    for image_id,r in enumerate(records):
        for box,score in zip(r['predictions'],r['scores']):predictions.append((float(score),image_id,np.asarray(box,dtype=float)))
    predictions.sort(key=lambda row:-row[0]);matched=[set() for _ in records];tp=[];fp=[]
    for score,image_id,box in predictions:
        gt=np.asarray(records[image_id]['ground_truth'],dtype=float).reshape((-1,4));ious=box_iou(box,gt)
        if len(ious):
            order=np.argsort(-ious);chosen=next((int(i) for i in order if ious[i]>=iou_threshold and int(i) not in matched[image_id]),None)
        else:chosen=None
        if chosen is None:tp.append(0);fp.append(1)
        else:matched[image_id].add(chosen);tp.append(1);fp.append(0)
    if not tp:return 0.0
    tp=np.cumsum(tp,dtype=float);fp=np.cumsum(fp,dtype=float);recall=tp/total_gt;precision=tp/np.maximum(tp+fp,1)
    return float(np.mean([np.max(precision[recall>=r],initial=0.0) for r in np.linspace(0,1,101)]))

def _operating_point(records,confidence=0.25,iou_threshold=0.5):
    tp=fp=fn=0
    for rec in records:
        gt=np.asarray(rec['ground_truth'],dtype=float).reshape((-1,4));used=set()
        ids=[i for i,s in enumerate(rec['scores']) if float(s)>=confidence];ids.sort(key=lambda i:-float(rec['scores'][i]))
        for i in ids:
            ious=box_iou(rec['predictions'][i],gt)
            order=np.argsort(-ious) if len(ious) else []
            chosen=next((int(j) for j in order if ious[j]>=iou_threshold and int(j) not in used),None)
            if chosen is None:fp+=1
            else:tp+=1;used.add(chosen)
        fn+=len(gt)-len(used)
    precision=tp/(tp+fp) if tp+fp else 0.0;recall=tp/(tp+fn) if tp+fn else 0.0
    return {'precision':precision,'recall':recall,'f1':2*precision*recall/(precision+recall) if precision+recall else 0.0,'true_positives':tp,'false_positives':fp,'false_negatives':fn}

def best_f1_operating_point(records,thresholds=None,iou_threshold=0.5):
    """Find the best measured F1 threshold without changing the fixed report point."""
    thresholds=thresholds or [round(0.05*i,2) for i in range(1,20)]
    best=None
    for threshold in thresholds:
        point=_operating_point(records,threshold,iou_threshold)
        if best is None or point['f1']>best['f1']:
            best={**point,'confidence_threshold':threshold}
    return best

def compute_detection_metrics(records,confidence_threshold=0.25):
    """Calculate AP from ranked boxes, and P/R/F1 at a declared confidence."""
    if not records:raise ValueError('Cannot evaluate an empty dataset.')
    if any(not r.get('ground_truth') for r in records):raise ValueError('Each evaluation image must have at least one labelled object.')
    point=_operating_point(records,confidence_threshold,0.5)
    aps={f'{t:.2f}':_ap_101(None,records,t) for t in IOU_THRESHOLDS}
    return {**point,'map50':aps['0.50'],'map50_95':sum(aps.values())/len(aps),'ap_by_iou':aps,'confidence_threshold':confidence_threshold,'iou_threshold':0.5,'best_f1':best_f1_operating_point(records)}

def detection_metrics(predictions,ground_truths,iou_threshold=0.5):
    """Backward-compatible helper for the original unmeasured-metrics API."""
    if not ground_truths:return {'precision':None,'recall':None,'f1':None,'map':None,'note':'No labelled evaluation dataset; quantitative accuracy has not been measured.'}
    tp=sum(bool(p.get('matched')) for p in predictions);fp=len(predictions)-tp;fn=len(ground_truths)-tp
    precision=tp/(tp+fp) if tp+fp else 0.0;recall=tp/(tp+fn) if tp+fn else 0.0
    return {'precision':precision,'recall':recall,'f1':2*precision*recall/(precision+recall) if precision+recall else 0.0,'map':None,'note':f'mAP requires IoU-based benchmark evaluation at threshold {iou_threshold}.'}

def _to_numpy(value):
    if hasattr(value,'detach'):value=value.detach()
    if hasattr(value,'cpu'):value=value.cpu()
    if hasattr(value,'numpy'):value=value.numpy()
    return np.asarray(value)

def evaluate_dataset(root:Path,model_path=None,progress=None,imgsz=640):
    root=Path(root);meta=validate_local_dataset(root);images=sorted((root/'images'/'validation').glob('*.jpg'))
    if not images:raise ValueError('SKU-110K validation subset is empty.')
    cfg=get_config(service='ml')
    use_sagemaker=cfg.ml_backend=='sagemaker' and not model_path
    model=None if use_sagemaker else get_model(model_path)
    checkpoint=(f"SageMaker endpoint:{cfg.sagemaker_endpoint_name}" if use_sagemaker else
        str(Path(model_path).resolve()) if model_path else (str(Path(MODEL_PATH).resolve()) if Path(MODEL_PATH).exists() else 'yolov8n.pt (Ultralytics default checkpoint)'))
    records=[];total_inference=0.0;errors=[]
    for number,path in enumerate(images,1):
        ann=json.loads((root/'annotations'/'validation'/(path.stem+'.json')).read_text(encoding='utf-8'))
        x,y,w,h=np.asarray(ann['boxes_xywh'],dtype=float).T
        gt=np.column_stack((x,y,x+w,y+h))
        with Image.open(path) as im:image=im.convert('RGB')
        if use_sagemaker:
            try:
                from ai.detector import _detect_sagemaker
                remote=_detect_sagemaker(image,0.001,persist=False)
            except Exception as exc:raise RuntimeError(f'SageMaker inference failed on {path.name}: {exc}') from exc
            total_inference+=remote['inference_ms']/1000
            pred_boxes=np.asarray([d['box'] for d in remote['detections']],dtype=float).reshape((-1,4))
            scores=np.asarray([d['confidence'] for d in remote['detections']],dtype=float)
        else:
            begin=time.perf_counter()
            try:
                result=model.predict(source=np.asarray(image),device='cpu',imgsz=imgsz,conf=0.001,iou=0.7,max_det=1000,agnostic_nms=True,verbose=False)[0]
            except Exception as exc:raise RuntimeError(f'CPU inference failed on {path.name}: {exc}') from exc
            total_inference+=time.perf_counter()-begin
            pred_boxes=_to_numpy(result.boxes.xyxy).reshape((-1,4))
            scores=_to_numpy(result.boxes.conf).reshape(-1)
        if len(pred_boxes)!=len(scores):raise RuntimeError('Model returned inconsistent box and confidence counts.')
        records.append({'image_id':path.stem,'predictions':pred_boxes.tolist(),'scores':scores.tolist(),'ground_truth':gt.tolist()})
        if progress:progress(number,len(images),f"Evaluating image {number} of {len(images)} on {'SageMaker' if use_sagemaker else 'CPU'}…")
    metrics=compute_detection_metrics(records)
    output={'dataset':meta['dataset'],'dataset_name':meta['display_name'],'split':'validation','class_name':'object','protocol':'Class-agnostic: every model box is treated as the single SKU-110K object class; category IDs are ignored. Predictions are greedily matched one-to-one to ground truth by IoU. P/R/F1 use confidence ≥0.25 and IoU ≥0.50. AP uses 101-point interpolation over all predictions with confidence ≥0.001; mAP@0.5:0.95 averages IoU thresholds 0.50:0.05:0.95.','precision':metrics['precision'],'recall':metrics['recall'],'f1':metrics['f1'],'map50':metrics['map50'],'map50_95':metrics['map50_95'],'ap_by_iou':metrics['ap_by_iou'],'best_f1':metrics['best_f1'],'imgsz':imgsz,'confidence_threshold':metrics['confidence_threshold'],'iou_threshold':metrics['iou_threshold'],'inference_ms_per_image':total_inference*1000/len(images),'inference_total_seconds':total_inference,'evaluated_image_count':len(images),'annotation_count':meta['annotation_count'],'model_checkpoint':checkpoint,'evaluated_at':datetime.now(timezone.utc).astimezone().isoformat(timespec='seconds'),'device':'SageMaker endpoint' if use_sagemaker else 'CPU','class_agnostic':True}
    target=result_path(root);tmp=target.with_suffix('.json.part');tmp.write_text(json.dumps(output,indent=2),encoding='utf-8');tmp.replace(target)
    return output

def load_saved_evaluation(root:Path):
    path=result_path(root)
    if not path.is_file():return None
    try:return json.loads(path.read_text(encoding='utf-8'))
    except (OSError,json.JSONDecodeError):return None
