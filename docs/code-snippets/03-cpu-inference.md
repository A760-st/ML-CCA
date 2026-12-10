# 3. CPU inference and box extraction

**Source:** [`ai/detector.py`](../../ai/detector.py), function `_detect_local` (lines 13–28).

```python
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
```

**Role:** Run actual YOLO inference on CPU at 640 px, extract each model class, confidence and integer `xyxy` box, persist successful detections, and return the model's annotated image. Confidence is a per-box score, not accuracy. A real verification run used `sku110k_val_000000.jpg` and the local checkpoint; the live UI returned 23 detections. The crowded labels in the screenshot are an observed visualization limitation.
