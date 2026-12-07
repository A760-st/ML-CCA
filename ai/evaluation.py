def detection_metrics(predictions,ground_truths,iou_threshold=0.5):
    # Input: matched class/box records from a labelled evaluation pipeline.
    if not ground_truths:return {'precision':None,'recall':None,'f1':None,'map':None,'note':'No labelled evaluation dataset; quantitative accuracy has not been measured.'}
    tp=sum(bool(p.get('matched')) for p in predictions); fp=len(predictions)-tp; fn=len(ground_truths)-tp
    precision=tp/(tp+fp) if tp+fp else 0;recall=tp/(tp+fn) if tp+fn else 0
    f1=2*precision*recall/(precision+recall) if precision+recall else 0
    return {'precision':precision,'recall':recall,'f1':f1,'map':None,'note':'mAP requires a complete labelled benchmark and is not inferred from single-image predictions.'}
