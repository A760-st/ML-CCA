import time
from pathlib import Path
import numpy as np
from ai.image_processor import read_image
from ai.model_manager import get_model
from ai.product_classifier import map_category
from backend.database import transaction

def detect(data,conf=0.25,model_path=None):
    image=read_image(data); model=get_model(model_path); start=time.perf_counter()
    try:results=model.predict(source=np.asarray(image),device='cpu',imgsz=640,conf=float(conf),verbose=False)
    except Exception as exc:raise RuntimeError(f'YOLO inference failed: {exc}') from exc
    ms=(time.perf_counter()-start)*1000; result=results[0]; names=result.names; found=[]
    for box in result.boxes:
        cls=int(box.cls.item()); score=float(box.conf.item()); label=names[cls] if isinstance(names,dict) else names[cls]
        xyxy=[int(v) for v in box.xyxy[0].tolist()]
        found.append({'class':str(label),'category':map_category(label),'confidence':score,'box':xyxy})
    # Dense shelf images can return many boxes; persist the result atomically.
    model_name='YOLOv8n-COCO' if not model_path else Path(model_path).name
    if found:
        with transaction() as c:
            c.executemany('INSERT INTO detection_history(model_name,detected_class,confidence,inference_ms) VALUES(?,?,?,?)',[(model_name,d['class'],d['confidence'],ms) for d in found])
    annotated=result.plot()[:,:,::-1].copy()
    return {'detections':found,'annotated':annotated,'inference_ms':ms,'model':'YOLOv8n (pretrained COCO; CPU)' if not model_path else f'{Path(model_path).name} (custom warehouse model; CPU)'}
