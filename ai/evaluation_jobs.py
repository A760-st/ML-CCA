"""Background execution and progress reporting for dataset load/evaluation."""
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from uuid import uuid4
from config import DATA_DIR
from ai.sku110k_dataset import load_sample_dataset
from ai.evaluation import evaluate_dataset
from ai.sku110k_dataset import import_dataset_from_storage
from backend.cloud_config import get_config
from backend.storage import get_storage

DATASET_ROOT=DATA_DIR/'sku110k'
STORAGE_DATASET_ROOT=DATA_DIR/'sku110k_storage'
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

def start_storage_dataset_import(prefix):
    def work(progress):
        cfg=get_config()
        if cfg.storage_backend!='s3':
            raise ValueError('Set STORAGE_BACKEND=s3 and configure a private bucket before importing this dataset.')
        store=get_storage(cfg)
        return import_dataset_from_storage(store,prefix,STORAGE_DATASET_ROOT,progress=progress)
    return _start('storage_import',work)

def start_model_evaluation(model_path=None,root=None):
    def work(progress):
        result=evaluate_dataset(root or DATASET_ROOT,model_path=model_path,progress=progress)
        storage_cfg=get_config(service='storage')
        if storage_cfg.storage_backend=='s3':
            try:
                from uuid import uuid4
                store=get_storage(storage_cfg)
                path=(root or DATASET_ROOT)/'evaluation_results.json'
                key=f"smartfulfill/datasets/evaluation/reports/{result['dataset']}/{uuid4().hex}.json"
                store.upload_file(key,path,content_type='application/json',metadata={
                    'dataset':result['dataset'],'split':result['split'],
                    'model':result['model_checkpoint'][:200]})
                result['report_storage_status']='uploaded'
                result['report_storage_key']=key
            except Exception as exc:
                result['report_storage_status']='upload_failed'
                result['report_storage_error_type']=type(exc).__name__
        else:
            result['report_storage_status']='local'
        return result
    return _start('evaluation',work)

def start_sagemaker_training(*,job_name,role_arn,training_image_uri,dataset_prefix,output_prefix,
                             instance_type='ml.m5.large',max_runtime_seconds=3600):
    def work(progress):
        from backend.sagemaker_adapter import SageMakerAdapter,upload_validated_dataset
        cfg=get_config(service='ml')
        if cfg.ml_backend!='sagemaker':
            raise ValueError('Set ML_BACKEND=sagemaker to enable an explicitly requested training job.')
        if not cfg.aws_region:
            raise ValueError('AWS_REGION is required to submit SageMaker training.')
        storage_cfg=get_config(service='storage')
        if storage_cfg.storage_backend!='s3':
            raise ValueError('SageMaker training requires STORAGE_BACKEND=s3 and a configured private bucket.')
        store=get_storage(storage_cfg)
        dataset=upload_validated_dataset(store,DATASET_ROOT,dataset_prefix,progress)
        adapter=SageMakerAdapter.from_config(cfg)
        progress(1,1,'Validated data uploaded. Submitting the explicitly requested SageMaker training job…')
        result=adapter.start_training(**{
            'job_name':job_name,'role_arn':role_arn,'training_image_uri':training_image_uri,
            'validated_dataset':dataset,'output_s3_uri':output_prefix,
            'instance_type':instance_type,'max_runtime_seconds':max_runtime_seconds})
        return {**result,'dataset':{'id':dataset.dataset_id,'split':dataset.split,
            'images':dataset.image_count,'annotations':dataset.annotation_count,
            'manifest_sha256':dataset.manifest_sha256,'s3_uri':dataset.s3_uri}}
    return _start('sagemaker_training',work)
