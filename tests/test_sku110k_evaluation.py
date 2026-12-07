import io
import json
from pathlib import Path
import numpy as np
import pytest
from PIL import Image
from ai.sku110k_dataset import DATASET_ID,validate_local_dataset,load_sample_dataset,image_dir,annotation_dir,manifest_path
from ai.evaluation import box_iou,compute_detection_metrics,evaluate_dataset

def make_dataset(root,count=2):
    image_dir(root).mkdir(parents=True);annotation_dir(root).mkdir(parents=True)
    total=0
    for i in range(count):
        name=f'sku110k_val_{i:06d}';Image.new('RGB',(32,24),'white').save(image_dir(root)/(name+'.jpg'))
        boxes=[[2,3,10,8],[18,4,8,10]];total+=len(boxes)
        (annotation_dir(root)/(name+'.json')).write_text(json.dumps({'dataset':DATASET_ID,'split':'validation','source_row':i,'class_name':'object','width':32,'height':24,'boxes_xywh':boxes}))
    manifest_path(root).write_text(json.dumps({'dataset':DATASET_ID,'display_name':'SKU-110K retail object detection dataset','split':'validation','image_count':count,'annotation_count':total}))

def test_dataset_load_preserves_original_labels_and_avoids_full_archive(tmp_path,monkeypatch):
    payload=io.BytesIO();Image.new('RGB',(32,24),'white').save(payload,format='JPEG');raw=payload.getvalue()
    row={'row_idx':4,'row':{'image':{'src':'https://example.invalid/image.jpg','width':32,'height':24},'objects':{'bbox':[[2,3,10,8]],'category':[0]}}}
    monkeypatch.setattr('ai.sku110k_dataset._fetch_json',lambda url:{'rows':[row]})
    def downloader(url,path,total):path.write_bytes(raw);return len(raw)
    monkeypatch.setattr('ai.sku110k_dataset._download_image',downloader)
    result=load_sample_dataset(tmp_path,count=1)
    assert result['ready'] and result['image_count']==1 and result['annotation_count']==1
    ann=json.loads((annotation_dir(tmp_path)/'sku110k_val_000004.json').read_text())
    assert ann['boxes_xywh']==[[2.0,3.0,10.0,8.0]]
    assert validate_local_dataset(tmp_path)['split']=='validation'

def test_missing_or_corrupt_images_and_annotations_are_rejected(tmp_path):
    make_dataset(tmp_path,1)
    (annotation_dir(tmp_path)/'sku110k_val_000000.json').unlink()
    with pytest.raises(ValueError,match='Missing annotation'):validate_local_dataset(tmp_path)
    ann=annotation_dir(tmp_path)/'sku110k_val_000000.json'
    ann.write_text(json.dumps({'class_name':'object','width':32,'height':24,'boxes_xywh':[[2,3,10,8]]}))
    (image_dir(tmp_path)/'sku110k_val_000000.jpg').write_bytes(b'not an image')
    with pytest.raises(ValueError,match='Corrupt or unreadable image'):validate_local_dataset(tmp_path)

def test_empty_dataset_is_rejected(tmp_path):
    with pytest.raises(ValueError,match='not loaded'):validate_local_dataset(tmp_path)
    with pytest.raises(ValueError,match='empty dataset'):compute_detection_metrics([])

def test_box_iou_and_genuine_average_precision_metrics():
    assert box_iou([0,0,10,10],[[0,0,10,10],[20,20,30,30]]).tolist()==[1.0,0.0]
    records=[{'image_id':'a','ground_truth':[[0,0,10,10]],'predictions':[[0,0,10,10],[0,0,10,10]],'scores':[0.95,0.80]}]
    metrics=compute_detection_metrics(records,confidence_threshold=0.25)
    assert metrics['true_positives']==1 and metrics['false_positives']==1 and metrics['false_negatives']==0
    assert metrics['precision']==0.5 and metrics['recall']==1.0
    assert metrics['map50']==1.0 and metrics['map50_95']==1.0
    with pytest.raises(ValueError,match='empty dataset'):compute_detection_metrics([])

def test_evaluation_uses_actual_model_api_and_saves_metrics(tmp_path,monkeypatch):
    make_dataset(tmp_path,2)
    class Boxes:
        xyxy=np.array([[2,3,12,11],[18,4,26,14]],dtype=float)
        conf=np.array([0.9,0.8],dtype=float)
    class Output:boxes=Boxes()
    class Model:
        def predict(self,**kwargs):assert kwargs['device']=='cpu' and kwargs['agnostic_nms'];return [Output()]
    monkeypatch.setattr('ai.evaluation.get_model',lambda path:Model())
    monkeypatch.setattr('ai.evaluation.MODEL_PATH',tmp_path/'absent.pt')
    progress=[];result=evaluate_dataset(tmp_path,progress=lambda a,b,msg:progress.append((a,b)))
    assert result['evaluated_image_count']==2 and result['device']=='CPU'
    assert result['precision']==1 and result['recall']==1 and result['map50']==1
    assert result['model_checkpoint'].startswith('yolov8n.pt')
    assert progress[-1][0]==2 and (tmp_path/'evaluation_results.json').is_file()
