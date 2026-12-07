"""Background execution and progress reporting for dataset load/evaluation."""
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from uuid import uuid4
from config import DATA_DIR
from ai.sku110k_dataset import load_sample_dataset
from ai.evaluation import evaluate_dataset

DATASET_ROOT=DATA_DIR/'sku110k'
_executor=ThreadPoolExecutor(max_workers=1,thread_name_prefix='sku110k')
_lock=Lock()
_job={'id':None,'kind':None,'status':'idle','progress':0.0,'total':0,'message':'','result':None,'error':None}

def job_status():
    with _lock:return dict(_job)

def _update(**values):
    with _lock:_job.update(values)

def _start(kind,work):
    with _lock:
        if _job['status']=='running':return dict(_job)
        _job.update({'id':str(uuid4()),'kind':kind,'status':'running','progress':0.0,'total':0,'message':'Starting…','result':None,'error':None})
        job_id=_job['id']
    def run():
        try:
            result=work(lambda done,total,message:_update(progress=done/total if total else 0.0,total=total,message=message))
            _update(id=job_id,status='completed',progress=1.0,message='Complete.',result=result,error=None)
        except Exception as exc:_update(id=job_id,status='error',message='Operation failed.',error=str(exc),result=None)
    _executor.submit(run)
    return job_status()

def start_dataset_load(count=64):
    return _start('download',lambda progress:load_sample_dataset(DATASET_ROOT,count=count,progress=progress))

def start_model_evaluation(model_path=None):
    return _start('evaluation',lambda progress:evaluate_dataset(DATASET_ROOT,model_path=model_path,progress=progress))
