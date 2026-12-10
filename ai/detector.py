import time
from pathlib import Path
import base64
from io import BytesIO
import numpy as np
from PIL import ImageDraw
from ai.image_processor import read_image
from ai.model_manager import get_model
from ai.product_classifier import map_category
from backend.database import transaction
from backend.cloud_config import get_config

def _detect_local(image,conf=0.25,model_path=None):
    model=get_model(model_path); start=time.perf_counter()
    try:results=model.predict(source=np.asarray(image),device='cpu',imgsz=640,conf=float(conf),verbose=False)
    except Exception as exc:raise RuntimeError(f'YOLO inference failed: {exc}') from exc
    ms=(time.perf_counter()-start)*1000; result=results[0]; names=result.names; found=[]
    for box in result.boxes:
        cls=int(box.cls.item()); score=float(box.conf.item()); label=names[cls] if isinstance(names,dict) else names[cls]
        xyxy=[int(v) for v in box.xyxy[0].tolist()]
        found.append({'class':str(label),'category':map_category(label),'confidence':score,'box':xyxy})
    # Preserve the original local detector plotting, persistence and labels.
    model_name='YOLOv8n-COCO' if not model_path else Path(model_path).name
    if found:
        with transaction() as c:
            c.executemany('INSERT INTO detection_history(model_name,detected_class,confidence,inference_ms) VALUES(?,?,?,?)',[(model_name,d['class'],d['confidence'],ms) for d in found])
    annotated=result.plot()[:,:,::-1].copy()
    return {'detections':found,'annotated':annotated,'inference_ms':ms,'model':'YOLOv8n (pretrained COCO; CPU)' if not model_path else f'{Path(model_path).name} (custom warehouse model; CPU)'}

def _record_and_annotate(image,found,ms,model_name,persist=True):
    if found and persist:
        with transaction() as c:
            c.executemany('INSERT INTO detection_history(model_name,detected_class,confidence,inference_ms) VALUES(?,?,?,?)',[(model_name,d['class'],d['confidence'],ms) for d in found])
    annotated=image.copy();draw=ImageDraw.Draw(annotated)
    for d in found:
        x1,y1,x2,y2=d['box'];draw.rectangle((x1,y1,x2,y2),outline='#ff3030',width=3)
        draw.text((x1,max(0,y1-16)),f"{d['class']} {d['confidence']:.2f}",fill='#ff3030')
    return {'detections':found,'annotated':np.asarray(annotated),'inference_ms':ms,'model':model_name}

def _detect_sagemaker(image,conf,persist=True):
    from backend.sagemaker_adapter import SageMakerAdapter
    buffer=BytesIO();safe=image.copy();safe.thumbnail((1280,1280));remote_width,remote_height=safe.size
    safe.save(buffer,format='JPEG',quality=85,optimize=True)
    encoded=base64.b64encode(buffer.getvalue()).decode('ascii')
    start=time.perf_counter()
    response=SageMakerAdapter.from_config().infer({'image_base64':encoded,'image_width':remote_width,
        'image_height':remote_height,'confidence':float(conf)})
    elapsed=(time.perf_counter()-start)*1000
    values=response.get('detections')
    if not isinstance(values,list):raise ValueError("SageMaker detector response must contain a detections list.")
    found=[]
    for entry in values:
        if not isinstance(entry,dict):raise ValueError("SageMaker detection entries must be objects.")
        label=entry.get('class');score=entry.get('confidence');box=entry.get('box')
        if not isinstance(label,str) or not label or len(label)>128:raise ValueError("SageMaker detection class is invalid.")
        if not isinstance(score,(int,float)) or isinstance(score,bool) or not 0<=score<=1:raise ValueError("SageMaker detection confidence is invalid.")
        if not isinstance(box,(list,tuple)) or len(box)!=4:raise ValueError("SageMaker detection box must be xyxy.")
        x1,y1,x2,y2=map(float,box)
        if not (0<=x1<x2<=remote_width and 0<=y1<y2<=remote_height):raise ValueError("SageMaker detection box lies outside the submitted image.")
        sx=image.width/remote_width;sy=image.height/remote_height
        found.append({'class':label,'category':map_category(label),'confidence':float(score),
            'box':[round(x1*sx),round(y1*sy),round(x2*sx),round(y2*sy)]})
    return _record_and_annotate(image,found,elapsed,f"SageMaker endpoint · {get_config(service='ml').sagemaker_endpoint_name}",persist=persist)

def detect(data,conf=0.25,model_path=None):
    image=read_image(data);cfg=get_config(service='ml')
    if cfg.ml_backend=='sagemaker' and not model_path:
        from backend.sagemaker_adapter import infer_with_local_fallback
        result=infer_with_local_fallback(lambda:_detect_sagemaker(image,conf),
            lambda:_detect_local(image,conf,model_path),allow_fallback=cfg.ml_local_fallback)
        out=result['result']
        if result['fallback']:out['model']+=' (local fallback; SageMaker unavailable)'
        return out
    return _detect_local(image,conf,model_path)
