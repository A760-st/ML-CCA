import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.io as pio
pio.templates.default='plotly_dark'
from backend.cloud_config import CloudConfig
from dashboard.styles import CSS
from backend.database import init_db,connect,transaction
from backend.inventory_service import list_products,add_product,update_stock,edit_product,delete_product
from backend.demand_forecasting import demand_forecasts
from backend.order_service import create_order,list_orders,get_order,cancel_order
from backend.order_batching import preview_order_batches
from backend.forecast_evaluation import compare_forecast_methods
from backend.congestion_intelligence import congestion_data_snapshot
from backend.fulfilment_engine import execute_order
from backend.analytics_service import summary,order_trend,category_stock,metrics,digital_twin_metrics
from backend.warehouse_service import list_robots,ensure_robots
from robotics.warehouse_map import ROWS,COLS,PACKING,DISPATCH,OBSTACLES,SHELVES,PICKING_STATIONS,CHARGING_STATIONS,ENTRANCES
from robotics.astar import astar,path_length
from robotics.route_optimizer import optimise_stops
from robotics.simulation_service import (SIM_STEP_SECONDS,simulation_state,start_simulation,pause_simulation,resume_simulation,reset_simulation,set_simulation_speed,tick_simulation,robot_snapshots,order_board,live_metrics,create_random_order,add_obstacle,remove_obstacle,add_robot,list_dynamic_obstacles,set_robot_availability,set_robot_battery,simulate_product_unavailable,reassign_unstarted_job)
from robotics.route_comparison import compare_routes
from robotics.coordinated_routes import plan_coordinated_routes
from robotics.congestion_routing import observed_cell_congestion,compare_congestion_routes
from robotics.experiments import run_reproducible_experiment,save_experiment,list_experiments
from backend.activity_service import recent_activity
from config import CUSTOM_DETECTOR_PATH
from backend.database import recover_simulation_after_restart
@st.cache_resource(show_spinner=False)
def _prepare_database():
    init_db();ensure_robots();recover_simulation_after_restart();return True
_prepare_database()
st.set_page_config(page_title='SmartFulfill AI',page_icon='📦',layout='wide');st.markdown(CSS,unsafe_allow_html=True)
NAV=['Warehouse Overview','AI Product Detection','Inventory Management','Customer Orders','Robot Simulation','Route Optimisation','Performance Analytics','About the Project']
with st.sidebar:
    selected=CloudConfig.from_env()
    st.markdown('# SmartFulfill AI');st.caption('INTELLIGENT WAREHOUSE OPERATIONS'); page=st.radio('Navigation',NAV);st.divider()
    twin_status=simulation_state()['status'];status_class={'RUNNING':'running','PAUSED':'paused','STOPPED':'stopped'}.get(twin_status,'stopped')
    st.markdown(f'<div class="sf-system-card"><div class="sf-system-row"><span class="sf-status-dot sf-status-{status_class}"></span>Digital twin · {twin_status}</div><div class="sf-system-meta">Local runtime · {selected.database_backend}</div></div>',unsafe_allow_html=True)
    st.caption(f"Selected adapters (not live connectivity): {selected.database_backend} · {selected.storage_backend} · {selected.ml_backend} · {selected.iot_backend}")
def heading(title,sub):
    st.markdown('<div class="sf-page-kicker">SMARTFULFILL AI · AUTONOMOUS WAREHOUSE INTELLIGENCE</div>',unsafe_allow_html=True)
    st.title(title);st.caption(sub)
def metric_row(values):
    cols=st.columns(len(values))
    for col,(label,value) in zip(cols,values):col.metric(label,value)
def warehouse_plot(route=None,routes=None):
    route=set(route or []); routes=routes or []; xs=[];ys=[];colors=[];symbols=[];texts=[]
    route_colors={'R-01':'#2563eb','R-02':'#dc2626','R-03':'#16a34a','R-04':'#9333ea','R-05':'#ea580c'}
    for y in range(ROWS):
        for x in range(COLS):
            p=(x,y);xs.append(x);ys.append(y)
            if p in OBSTACLES:colors.append('#26374a');symbols.append('square');texts.append('Blocked aisle')
            elif p==PACKING:colors.append('#16a085');symbols.append('diamond');texts.append('Packing station')
            elif p in route:colors.append('#54a6ff');symbols.append('circle');texts.append('Optimised path')
            elif p in [(r['x'],r['y']) for r in list_products()]:colors.append('#e9a23b');symbols.append('square');texts.append('Storage location')
            elif p in SHELVES:colors.append('#9a6a3a');symbols.append('square');texts.append('Shelf')
            else:colors.append('#dce5ef');symbols.append('square');texts.append('Aisle')
    import plotly.graph_objects as go
    fig=go.Figure(go.Scatter(x=xs,y=ys,mode='markers',text=texts,hovertemplate='%{text}<extra></extra>',marker={'size':13,'color':colors,'symbol':symbols,'line':{'width':0.4,'color':'white'}},name='Warehouse'))
    for pts,label,color,symbol in [(PICKING_STATIONS,'Picking station','#7c3aed','triangle-up'),(CHARGING_STATIONS,'Charging','#22c55e','hexagon'),([DISPATCH],'Dispatch','#f97316','star'),(ENTRANCES,'Entry / exit','#06b6d4','circle')]:
        fig.add_scatter(x=[p[0] for p in pts],y=[p[1] for p in pts],mode='markers',name=label,marker={'size':18,'color':color,'symbol':symbol})
    for obstacle in list_dynamic_obstacles():xs.append(obstacle[0]);ys.append(obstacle[1])
    if list_dynamic_obstacles():fig.add_scatter(x=[p[0] for p in list_dynamic_obstacles()],y=[p[1] for p in list_dynamic_obstacles()],mode='markers',name='Dynamic obstacle',marker={'size':18,'color':'#111827','symbol':'x'})
    robots=robot_snapshots()
    state_colors={'OFFLINE':'#64748b','CHARGING':'#16a34a','PICKING':'#7c3aed','WAITING':'#dc2626','RETURNING':'#f97316','RETURNING_TO_CHARGE':'#65a30d','NAVIGATING':'#1664b5','IDLE':'#0f766e'}
    for robot in robots:
        path=robot.get('planned_path') or []
        if len(path)>1:
            color=route_colors.get(robot['robot_id'],'#0891b2')
            fig.add_scatter(x=[cell[0] for cell in path],y=[cell[1] for cell in path],mode='lines',name=f"{robot['robot_id']} active path",line={'color':color,'width':2,'dash':'dot'},opacity=.75)
    for planned in routes:
        if not planned.get('path'):continue
        color=route_colors.get(planned['robot_id'],'#0891b2')
        p=planned['path']
        fig.add_scatter(x=[cell[0] for cell in p],y=[cell[1] for cell in p],mode='lines+markers',name=f"{planned['robot_id']} planned route",line={'color':color,'width':3},marker={'size':6,'color':color})
    for robot in robots:
        trail=robot['trail']
        if len(trail)>1:fig.add_scatter(x=[p[0] for p in trail],y=[p[1] for p in trail],mode='lines',name=f"{robot['robot_id']} trail",line={'color':'#60a5fa','width':2},opacity=.55,showlegend=False)
        if robot['destination_x'] is not None and (robot['display_x'],robot['display_y'])!=(robot['destination_x'],robot['destination_y']):
            color='#dc2626' if robot['battery_pct']<=22 else '#1664b5'
            fig.add_annotation(x=robot['destination_x'],y=robot['destination_y'],ax=robot['display_x'],ay=robot['display_y'],xref='x',yref='y',axref='x',ayref='y',showarrow=True,arrowhead=3,arrowsize=1.2,arrowwidth=2,arrowcolor=color,opacity=.8)
    robot_colors=['#64748b' if r['status']=='OFFLINE' else '#dc2626' if r['battery_pct']<=22 and r['state']!='CHARGING' else state_colors.get(r['state'],'#64748b') for r in robots]
    robot_labels=[f"{r['robot_id']} · {r['state']} · {r['battery_pct']:.0f}%" for r in robots]
    fig.add_scatter(x=[r['display_x'] for r in robots],y=[r['display_y'] for r in robots],mode='markers+text',text=[f"{r['robot_id']} · {r['state']}" for r in robots],customdata=robot_labels,hovertemplate='%{customdata}<extra></extra>',textposition='top center',name='Robots',marker={'size':21,'color':robot_colors,'symbol':'circle'})
    fig.update_layout(height=520,showlegend=True,legend=dict(orientation='h',y=1.02,font={'color':'#c7d9ec'}),font={'color':'#d8e8f7'},plot_bgcolor='#0c1b2d',paper_bgcolor='#0c1b2d',margin=dict(l=10,r=10,t=20,b=10),xaxis=dict(range=[-.5,COLS-.5],constrain='domain',dtick=1,showgrid=True,gridcolor='#1b3046',zerolinecolor='#29435c',tickfont={'color':'#91a8c0'},title='Column'),yaxis=dict(range=[-.5,ROWS-.5],dtick=1,autorange='reversed',showgrid=True,gridcolor='#1b3046',zerolinecolor='#29435c',tickfont={'color':'#91a8c0'},title='Row',scaleanchor='x'))
    return fig

if page=='Warehouse Overview':
    heading('Warehouse Overview','Live status from the local SmartFulfill database and simulator.')
    from components.warehouse_3d import enabled as warehouse_3d_enabled, warehouse_3d
    if warehouse_3d_enabled():
        try:
            products_3d=list_products();robots_3d=robot_snapshots();orders_3d=list_orders()
            open_order_ids={o['id'] for o in orders_3d if o['status'] in ('PENDING','PROCESSING','PICKING','PACKED')}
            selected_ids=set()
            if open_order_ids:
                with connect() as c:
                    rows=c.execute('SELECT DISTINCT product_id FROM order_items WHERE order_id IN ('+','.join('?' for _ in open_order_ids)+')',tuple(open_order_ids)).fetchall()
                selected_ids={int(r['product_id']) for r in rows}
            warehouse_snapshot={
                'products':[{'id':int(p['id']),'name':str(p['name']),'sku':str(p['sku']),'category':str(p['category']),'quantity':int(p['quantity']),'shelf':str(p['shelf']),'x':int(p['x']),'y':int(p['y']),'low_stock':bool(p['low_stock']),'selected':int(p['id']) in selected_ids} for p in products_3d],
                'robots':[{'robot_id':str(r['robot_id']),'state':str(r['state']),'status':str(r['status']),'battery_pct':float(r['battery_pct']),'display_x':float(r['display_x']),'display_y':float(r['display_y']),'destination_x':int(r['destination_x']) if r['destination_x'] is not None else None,'destination_y':int(r['destination_y']) if r['destination_y'] is not None else None,'planned_path':[[int(p[0]),int(p[1])] for p in r['planned_path']],'order_id':int(r['order_id']) if r['order_id'] is not None else None,'phase':str(r['phase']) if r['phase'] is not None else None} for r in robots_3d],
                'orders':[{'id':int(o['id']),'customer':str(o['customer']),'status':str(o['status']),'priority':str(o['priority']),'lifecycle':str(o['lifecycle']),'item_count':int(o['item_count'])} for o in orders_3d if o['status'] in ('PENDING','PROCESSING','PICKING','PACKED')][:12],
                'obstacles':[[int(x),int(y)] for x,y in list_dynamic_obstacles()],
                'static_obstacles':[[int(x),int(y)] for x,y in sorted(OBSTACLES)],
                'layout':{'rows':ROWS,'columns':COLS,'shelves':[[int(x),int(y)] for x,y in SHELVES],'picking':[[int(x),int(y)] for x,y in PICKING_STATIONS],'charging':[[int(x),int(y)] for x,y in CHARGING_STATIONS],'packing':[int(PACKING[0]),int(PACKING[1])],'dispatch':[int(DISPATCH[0]),int(DISPATCH[1])],'entrances':[[int(x),int(y)] for x,y in ENTRANCES]},
            }
        except Exception as exc:
            warehouse_snapshot={'error':f'The warehouse snapshot could not be loaded: {exc}'}
        try:
            warehouse_3d(warehouse_snapshot)
            if 'error' not in warehouse_snapshot:
                st.caption('Interactive 3D visualization of the existing warehouse snapshot. Selection is read-only; simulation and inventory actions remain in their existing screens.')
        except Exception as exc:
            st.warning(f'The optional 3D view could not load; the existing warehouse map is shown instead. Details: {exc}')
    @st.fragment(run_every=3.0)
    def live_control_centre():
        s=summary();robots=robot_snapshots();products=list_products();orders=list_orders()
        active=sum(r['state'] in ('NAVIGATING','PICKING','WAITING','RETURNING','RETURNING_TO_CHARGE') for r in robots)
        idle=sum(r['status']=='AVAILABLE' and r['state']=='IDLE' for r in robots)
        charging=sum(r['state']=='CHARGING' for r in robots)
        processing=sum(o['status'] in ('PROCESSING','PICKING','PACKED') for o in orders)
        low=[p for p in products if p['low_stock']]
        occupied=len({(p['x'],p['y']) for p in products})
        metric_row([('Active robots',active),('Idle robots',idle),('Charging',charging),('Pending orders',sum(o['status']=='PENDING' for o in orders)),('Processing',processing),('Completed',s['completed']),('Product locations',occupied),('Low-stock alerts',len(low))])
        a,b=st.columns([1.7,1])
        with a:
            st.subheader('Warehouse floor · 2D fallback');st.plotly_chart(warehouse_plot(),width='stretch',key='overview_warehouse')
            st.caption(f"Inventory: {s['units']:,} units · {s['products']} products · {s['distance']:.0f} robot cells travelled · {s['avg_seconds']:.1f}s average simulated fulfilment")
        with b:
            st.subheader('Operational alerts')
            if low:st.warning('Low stock: '+', '.join(f"{p['name']} ({p['quantity']} units)" for p in low[:8]))
            else:st.success('No products are below their configured stock threshold.')
            offline=[r['robot_id'] for r in robots if r['status']=='OFFLINE']
            if offline:st.warning('Robots temporarily unavailable: '+', '.join(offline))
            st.subheader('Order queue')
            if orders:st.dataframe(pd.DataFrame(orders).head(8)[['id','customer','status','priority','lifecycle','item_count']],hide_index=True,width='stretch')
            else:st.info('No orders yet. Create one from Customer Orders.')
            st.subheader('Live warehouse events')
            events=recent_activity(8)
            if events:st.dataframe(pd.DataFrame(events)[['created_at','event_type','message','robot_id']],hide_index=True,width='stretch')
            else:st.caption('Recorded warehouse activity will appear here.')
        st.caption('Detection benchmark results are available on the AI Product Detection page. Status refreshes every 3 seconds; metrics are drawn from this local database and simulator.')
    live_control_centre()
elif page=='AI Product Detection':
    custom_available=CUSTOM_DETECTOR_PATH.exists()
    heading('AI Product Detection','Real model inference: local YOLO runs on CPU by default, with an optional configured SageMaker endpoint. Model class names are shown as trained; no substitute detections are generated.')
    if custom_available:
        model_choice=st.radio('Detection model',['Pretrained COCO','Custom warehouse detector'],horizontal=True)
        model_path=None if model_choice=='Pretrained COCO' else str(CUSTOM_DETECTOR_PATH)
    else:
        model_path=None;st.info('No trained custom warehouse model is installed. The pretrained YOLOv8n COCO model is active; its classes are not warehouse SKU labels.')
    st.caption('Upload a JPG, JPEG, or PNG image (maximum 10 MB), or take a photo using the browser camera widget.')
    upload=st.file_uploader('Choose image',type=['jpg','jpeg','png'],max_upload_size=10,key='det_upload'); camera=st.camera_input('Or use camera')
    source=upload or camera
    if source:
        from ai.image_processor import read_image
        try:
            raw=source.getvalue(); image=read_image(raw);st.image(image,caption='Input image',width="stretch")
            if st.button('Run model detection',type='primary'):
                with st.spinner('Loading/running selected YOLO model on CPU…'):
                    from ai.detector import detect
                    try:out=detect(raw,model_path=model_path);st.session_state['last_detection']={'raw':raw,'out':out}
                    except Exception as e:st.error(str(e))
            saved=st.session_state.get('last_detection')
            if saved and saved['raw']==raw:
                out=saved['out'];st.subheader('Annotated inference result');st.image(out['annotated'],width="stretch");st.success(f"{len(out['detections'])} object(s) · {out['inference_ms']:.1f} ms · {out['model']}")
                if out['detections']:
                    st.dataframe(pd.DataFrame([{**d,'confidence':f"{d['confidence']:.1%}"} for d in out['detections']]),hide_index=True,width="stretch")
                    idx=st.selectbox('Select a detection to add as inventory',range(len(out['detections'])),format_func=lambda i:f"{out['detections'][i]['class']} — {out['detections'][i]['category']}")
                    d=out['detections'][idx]
                    if d['category']=='Unknown':st.warning('This COCO class is not mapped to a supported product category. It will not be silently relabelled.')
                    with st.form('save_detection'):
                        pname=st.text_input('Inventory product name',value=d['class']);cat=st.selectbox('Category',['Electronics','Household','Clothing','Footwear','Accessories','Bottles','Packaging'],index=0 if d['category']=='Unknown' else ['Electronics','Household','Clothing','Footwear','Accessories','Bottles','Packaging'].index(d['category']));sku=st.text_input('SKU',value='DET-'+pd.Timestamp.now().strftime('%H%M%S'));qty=st.number_input('Initial quantity',min_value=0,value=1);shelf=st.text_input('Shelf',value='NEW-01');x=st.number_input('Grid column',min_value=0,max_value=COLS-1,value=2);y=st.number_input('Grid row',min_value=0,max_value=ROWS-1,value=2)
                        if st.form_submit_button('Save product to inventory'):
                            try:add_product(pname,cat,sku,qty,shelf,x,y);st.success('Product saved.')
                            except Exception as e:st.error(str(e))
                else:st.info('No objects were detected at the selected confidence threshold.')
        except Exception as e:st.error(str(e))
    st.divider()
    from ai.sku110k_dataset import dataset_status,DATASET_ID,HF_SOURCE,AUTHORS_SOURCE
    from ai.evaluation import load_saved_evaluation
    from ai.evaluation_jobs import DATASET_ROOT,STORAGE_DATASET_ROOT,job_status,start_dataset_load,start_model_evaluation,start_storage_dataset_import,start_sagemaker_training
    st.subheader('Dataset & Model Evaluation')
    st.caption('SKU-110K is a one-class dense retail-object detection benchmark. The sample loader uses 64 images from the authors’ original validation split and downloads only those labeled images.')
    status=dataset_status(DATASET_ROOT);storage_status=dataset_status(STORAGE_DATASET_ROOT);job=job_status();busy=job['status']=='running'
    info_col,button_col=st.columns([1.7,1])
    with info_col:
        st.markdown('**Dataset:** SKU-110K · **Class:** `object` (generic product box) · **Split:** validation')
        st.markdown(f"**Download status:** {status['status']} · **Labelled images:** {status.get('image_count',0)} · **Annotations:** {status.get('annotation_count',0):,}")
        st.caption('Academic and non-commercial use only. Attribute Goldman et al., CVPR 2019. Source: SKU-110K authors and FineDetection mirror.')
    with button_col:
        if st.button('Load Sample Dataset',disabled=busy or (status['ready'] and status['image_count']>=64),key='load_sku110k'):
            start_dataset_load(64);st.rerun()
        if st.button('Run Evaluation',disabled=busy or not status['ready'],type='primary',key='run_sku_eval'):
            st.session_state['evaluation_root']=str(DATASET_ROOT);start_model_evaluation(model_path,DATASET_ROOT);st.rerun()
    with st.expander('Optional dataset source from configured object storage'):
        from backend.cloud_config import CloudConfig
        try:
            cloud_cfg=CloudConfig.from_env()
            if cloud_cfg.storage_backend!='s3':
                st.info('Object storage is not configured. The local SKU-110K sample remains available without AWS.')
            else:
                st.markdown(f"**Imported dataset status:** {storage_status['status']} · **Images:** {storage_status.get('image_count',0)} · **Annotations:** {storage_status.get('annotation_count',0):,}")
                storage_prefix=st.text_input('Versioned dataset object prefix','smartfulfill/datasets/evaluation/sku110k',key='sku_storage_prefix')
                import_col,eval_col=st.columns(2)
                with import_col:
                    if st.button('Import labelled dataset from storage',disabled=busy or storage_status['ready'],key='import_sku_storage'):
                        start_storage_dataset_import(storage_prefix);st.rerun()
                with eval_col:
                    if st.button('Evaluate imported dataset',disabled=busy or not storage_status['ready'],key='eval_sku_storage'):
                        st.session_state['evaluation_root']=str(STORAGE_DATASET_ROOT);start_model_evaluation(model_path,STORAGE_DATASET_ROOT);st.rerun()
                st.caption('The importer downloads a versioned manifest, images, and annotation sidecars to a separate local cache, then validates the entire dataset before evaluation. Existing local samples are not overwritten.')
        except Exception as exc:
            st.error(f'Cloud storage configuration error: {exc}')
    try:
        from backend.cloud_config import CloudConfig
        cloud_cfg=CloudConfig.from_env()
        if cloud_cfg.ml_backend=='sagemaker':
            with st.expander('Optional SageMaker training (may incur AWS charges)'):
                storage_ready=cloud_cfg.storage_backend=='s3' and bool(cloud_cfg.s3_bucket)
                if not storage_ready:st.info('Configure S3 storage and a private bucket before preparing SageMaker training data.')
                st.caption('Training runs only after the confirmed button click, uses your validated local labeled sample, uploads its files to private S3, and starts one bounded CPU job. Provide a compatible ECR training container; no endpoint is created.')
                st.warning('The job may incur charges for up to the selected runtime. Review the role, container, dataset prefix, output path, region, and AWS cost guide before starting.')
                job_name=st.text_input('Training job name',value='smartfulfill-sku110k-v1',key='sm_job_name')
                role_arn=st.text_input('SageMaker execution role ARN',key='sm_role_arn')
                container_uri=st.text_input('Compatible ECR training image URI',key='sm_image_uri')
                prefix=st.text_input('Private S3 dataset prefix','smartfulfill/datasets/training/sku110k-v1',key='sm_data_prefix')
                output=f"s3://{cloud_cfg.s3_bucket}/smartfulfill/models/detection/{job_name.strip()}/"
                runtime=st.number_input('Maximum job runtime (seconds)',min_value=60,max_value=14400,value=3600,step=300,key='sm_runtime')
                confirmed=st.checkbox('I reviewed the AWS training job settings and possible charges.',key='sm_confirm')
                if st.button('Upload labeled data and start SageMaker training',disabled=busy or not confirmed or not status['ready'] or not storage_ready,type='primary',key='sm_start_training'):
                    start_sagemaker_training(job_name=job_name,role_arn=role_arn,training_image_uri=container_uri,
                        dataset_prefix=prefix,output_prefix=output,max_runtime_seconds=int(runtime));st.rerun()
                st.markdown('**Check an existing training job**')
                status_job=st.text_input('SageMaker training job name to inspect',value=st.session_state.get('sm_last_job_name',''),key='sm_status_job')
                if st.button('Check training job status',disabled=not status_job.strip(),key='sm_check_status'):
                    try:
                        from backend.sagemaker_adapter import SageMakerAdapter
                        st.session_state['sm_training_status']=SageMakerAdapter.from_config(cloud_cfg).training_status(status_job.strip())
                    except Exception as exc:st.error(f'Training status could not be retrieved: {exc}')
                if st.session_state.get('sm_training_status'):
                    training_info=st.session_state['sm_training_status']
                    st.info(f"Job {training_info['job_name']} · {training_info['status']} · artifact: {training_info.get('artifact_uri') or 'not available'}")
    except Exception as exc:
        st.error(f'SageMaker training configuration error: {exc}')
    @st.fragment(run_every=1.0 if busy else None)
    def dataset_evaluation_panel():
        current=job_status()
        # The fragment polls while a job is active. Once it finishes, rerun the
        # full page so Streamlit removes the polling timer and refreshes controls.
        if busy and current['status']!='running':st.rerun()
        if current['status']=='running':
            fraction=current['progress'] if current['total'] else 0.0
            st.progress(min(1.0,max(0.0,fraction)),text=current['message'] or 'Working…')
        elif current['status']=='error':st.error(current['error'] or 'Dataset operation failed.')
        elif current['status']=='completed' and current.get('kind')=='sagemaker_training':
            result=current.get('result') or {}
            if result.get('job_name'):st.session_state['sm_last_job_name']=result['job_name']
            st.success(f"SageMaker training job submitted: {result.get('job_name','unknown')} · {result.get('dataset',{}).get('images',0)} validated images · status: {result.get('status','unknown')}.")
        elif current['status']=='completed' and current.get('kind')=='evaluation':
            result=current.get('result') or {}
            if result.get('report_storage_status')=='upload_failed':
                st.warning(f"Evaluation completed and remains saved locally; S3 report upload failed ({result.get('report_storage_error_type','error')}).")
            elif result.get('report_storage_status')=='uploaded':
                st.caption(f"Evaluation report also stored in S3: {result.get('report_storage_key')}")
        selected_eval_root=Path(st.session_state.get('evaluation_root',str(DATASET_ROOT)))
        saved=load_saved_evaluation(selected_eval_root)
        if saved:
            st.markdown('#### Evaluation results')
            st.caption(f"{saved['dataset_name']} · {saved['evaluated_image_count']} validation images · {saved['evaluated_at']} · checkpoint `{saved['model_checkpoint']}`")
            cards=st.columns(5)
            for col,label,key in zip(cards,['Precision','Recall','F1-score','mAP@0.5','mAP@0.5:0.95'],['precision','recall','f1','map50','map50_95']):col.metric(label,f"{saved[key]*100:.2f}%")
            latency,images,ann=st.columns(3)
            latency.metric('Average inference time',f"{saved['inference_ms_per_image']:.1f} ms / image",'CPU · batch size 1')
            images.metric('Evaluated images',saved['evaluated_image_count'],saved['split'].capitalize())
            ann.metric('Ground-truth boxes',f"{saved['annotation_count']:,}",f"Class: {saved['class_name']}")
            values=[('Precision',saved['precision']),('Recall',saved['recall']),('F1-score',saved['f1']),('mAP@0.5',saved['map50']),('mAP@0.5:0.95',saved['map50_95'])]
            chart=px.bar(pd.DataFrame(values,columns=['Metric','Score']),x='Metric',y='Score',color='Metric',text_auto='.1%',range_y=[0,1],title='Class-agnostic object detection performance')
            chart.update_yaxes(tickformat='.0%',title='Score');chart.update_xaxes(title=None);chart.update_layout(showlegend=False,height=320,margin=dict(l=12,r=12,t=55,b=12),yaxis_gridcolor='#e8eef5')
            st.plotly_chart(chart,width='stretch',key='sku110k_eval_chart')
            st.caption('This evaluates localization of generic object boxes. It does not measure recognition of individual SKUs.')
            with st.expander('Evaluation protocol and dataset attribution'):
                st.write(saved['protocol'])
                st.markdown(f"Dataset source: [{HF_SOURCE}]({HF_SOURCE}) · [original authors’ project]({AUTHORS_SOURCE}). Academic and non-commercial use only; cite Goldman et al., *Precise Detection in Densely Packed Scenes*, CVPR 2019.")
        else:
            st.caption('Evaluation pending — load the sample dataset and run model evaluation.')
    dataset_evaluation_panel()
    with st.expander('Optional object storage and AWS configuration'):
        from backend.cloud_health import configuration_status
        from backend.cloud_config import CloudConfig
        try:
            cfg=CloudConfig.from_env()
            states=configuration_status(cfg)
            st.dataframe(pd.DataFrame([{'Service':v['service'],'Configuration status':v['status']} for v in states.values()]),hide_index=True,width='stretch')
            st.caption('Configured integrations have not been health-probed. AWS credentials are resolved by the SDK and are never displayed. Local inference, SQLite and simulation remain available.')
            if source is not None:
                if st.button('Save current image to selected object storage',key='store_detection_image'):
                    import io
                    from uuid import uuid4
                    from pathlib import PurePosixPath
                    from backend.storage import get_storage
                    name=getattr(source,'name','camera.jpg')
                    suffix=PurePosixPath(name).suffix.lower()
                    if suffix not in {'.jpg','.jpeg','.png'}:suffix='.jpg'
                    try:
                        key=f"smartfulfill/detection-results/{uuid4().hex}{suffix}"
                        info=get_storage(cfg).upload_stream(key,io.BytesIO(source.getvalue()),content_type={'jpg':'image/jpeg','jpeg':'image/jpeg','png':'image/png'}[suffix.lstrip('.')],metadata={'origin':'ai-product-detection'})
                        st.success(f"Saved {info.key} ({info.size:,} bytes) using {cfg.storage_backend} storage.")
                    except Exception as exc:st.error(f"Image was not saved: {exc}")
        except Exception as exc:st.error(f'Optional cloud configuration error: {exc}')
    with connect() as c:hist=[dict(r) for r in c.execute('SELECT * FROM detection_history ORDER BY id DESC LIMIT 100')]
    if hist:st.dataframe(pd.DataFrame(hist),hide_index=True,width="stretch")
elif page=='Inventory Management':
    heading('Inventory Management','Search, adjust stock, edit product records, and assign grid locations.')
    data=list_products(); cats=['All']+sorted({r['category'] for r in data});c1,c2=st.columns([2,1]);q=c1.text_input('Search by product or SKU');cat=c2.selectbox('Category',cats);rows=list_products(q,cat)
    st.dataframe(pd.DataFrame(rows),hide_index=True,width="stretch")
    if rows:
        st.warning('Low stock: '+', '.join(r['name'] for r in rows if r['low_stock']) if any(r['low_stock'] for r in rows) else 'No low-stock products in the current filter.')
        with st.expander('Update stock / edit / delete'):
            pid=st.selectbox('Product', [r['id'] for r in rows],format_func=lambda i:next((f"{r['name']} ({r['sku']})" for r in rows if r['id']==i),str(i)));item=next(r for r in rows if r['id']==pid)
            with st.form('inventory_edit'):
                qty=st.number_input('Set quantity',min_value=0,value=int(item['quantity']));shelf=st.text_input('Shelf',item['shelf']);x=st.number_input('Column',0,COLS-1,int(item['x']));y=st.number_input('Row',0,ROWS-1,int(item['y']));new_name=st.text_input('Name',item['name']);category=st.text_input('Category',item['category']);sku=st.text_input('SKU',item['sku']);submitted=st.form_submit_button('Save changes')
                if submitted:
                    try:update_stock(pid,quantity=qty);edit_product(pid,name=new_name,category=category,sku=sku,shelf=shelf,x=x,y=y);st.success('Inventory updated.');st.rerun()
                    except Exception as e:st.error(str(e))
            delta=st.number_input('Adjust stock by (+/-)',value=0,key='stockdelta')
            if st.button('Apply stock adjustment'):
                try:update_stock(pid,delta=delta);st.success('Stock adjusted.');st.rerun()
                except Exception as e:st.error(str(e))
            if st.button('Delete selected product'):
                try:delete_product(pid);st.success('Deleted.');st.rerun()
                except Exception as e:st.error(str(e))
    with st.expander('Add a product'):
        with st.form('add_product'):
            a,b,c=st.columns(3);name=a.text_input('Product name');category=b.selectbox('Category',['Electronics','Household','Clothing','Footwear','Accessories','Bottles','Packaging']);sku=c.text_input('SKU');qty=a.number_input('Quantity',min_value=0,value=1);shelf=b.text_input('Shelf');x=c.number_input('Column',0,COLS-1,2);y=a.number_input('Row',0,ROWS-1,2);weight=b.number_input('Unit weight (kg)',0.0,100.0,0.5);low=c.number_input('Low-stock threshold',0,100000,5)
            if st.form_submit_button('Add product'):
                try:add_product(name,category,sku,qty,shelf,x,y,weight,low);st.success('Product added.');st.rerun()
                except Exception as e:st.error(str(e))
    st.divider();st.subheader('Demand Forecast & Replenishment')
    st.caption('Uses completed, stock-deducted orders in this app’s recent 28-day history. These are local user-entered or simulated order records, not an external sales feed. Forecasts are withheld until a product has demand on at least five separate days; recommendations never change stock automatically.')
    forecast_rows=demand_forecasts()
    if forecast_rows:
        forecast_frame=pd.DataFrame([{
            'Product':r['name'],'SKU':r['sku'],'Current stock':r['current_stock'],
            'Recorded units / 28d':r['recorded_demand_units'],'Demand days':r['observed_order_days'],
            'Avg units / day':f"{r['daily_average']:.3f}" if r['daily_average'] is not None else 'Insufficient data',
            '7-day forecast':f"{r['forecast_7_day_units']:.1f}" if r['forecast_7_day_units'] is not None else '—',
            'Safety stock':r['safety_stock_units'] if r['safety_stock_units'] is not None else '—',
            'Reorder point':r['reorder_point_units'] if r['reorder_point_units'] is not None else '—',
            'Suggested reorder':r['suggested_reorder_quantity'] if r['suggested_reorder_quantity'] is not None else '—',
            'Stockout risk':r['stockout_risk'],
        } for r in forecast_rows])
        st.dataframe(forecast_frame,hide_index=True,width='stretch')
        reliable=[r for r in forecast_rows if r['forecast_reliable']]
        if reliable:
            top=sorted(reliable,key=lambda r:r['forecast_7_day_units'],reverse=True)[:12]
            chart=px.bar(pd.DataFrame(top),x='name',y='forecast_7_day_units',color='stockout_risk',title='Recorded-demand moving average · next 7 days',labels={'name':'Product','forecast_7_day_units':'Forecast units','stockout_risk':'Stockout risk'})
            st.plotly_chart(chart,width='stretch',key='demand_forecast_chart')
        else:st.info('Forecast pending: complete more orders across at least five distinct days before using a moving-average projection.')
    else:st.info('Add products to see their stock and forecast status.')
    with st.expander('Chronological forecast backtest'):
        if forecast_rows:
            forecast_product=st.selectbox('Product for forecast evaluation',[r['product_id'] for r in forecast_rows],format_func=lambda pid:next(f"{r['name']} ({r['sku']})" for r in forecast_rows if r['product_id']==pid),key='forecast_eval_product')
            if st.button('Evaluate moving-average forecast',key='evaluate_forecast'):
                st.session_state['forecast_eval_result']=compare_forecast_methods(forecast_product)
            evaluation=st.session_state.get('forecast_eval_result')
            if evaluation:
                st.caption(evaluation['split']+' · MAPE is computed over non-zero actual days only.')
                st.dataframe(pd.DataFrame([{'Method':name,'Status':v['status'],'Train days':v.get('train_days'),'Holdout days':v.get('holdout_days'),'MAE':v.get('mae'),'RMSE':v.get('rmse'),'MAPE %':v.get('mape_pct'),'Bias units/day':v.get('bias_units_per_day'),'Reason':v.get('message')} for name,v in evaluation['methods'].items()]),hide_index=True,width='stretch')
elif page=='Customer Orders':
    heading('Customer Orders','Create and track orders. Stock is checked when submitted and deducted atomically only on successful fulfilment.')
    products=list_products()
    with st.form('new_order'):
        customer=st.text_input('Customer name',value='Local Customer');priority=st.selectbox('Priority',['NORMAL','HIGH','URGENT','LOW']);st.caption('Enter the requested quantity for each product; leave at 0 to skip.');quantities={}
        cols=st.columns(3)
        for i,p in enumerate(products):quantities[p['id']]=cols[i%3].number_input(f"{p['name']} · available {p['quantity']}",0,10000,0,key=f"order_{p['id']}")
        if st.form_submit_button('Submit order'):
            selected={k:v for k,v in quantities.items() if v>0}
            try:oid=create_order(customer,selected,priority=priority);st.success(f'Order #{oid} submitted as PENDING · {priority} priority. Start the simulation to process it autonomously.');st.rerun()
            except Exception as e:st.error(str(e))
    orders=list_orders()
    if orders:
        st.subheader('Order history');st.dataframe(pd.DataFrame(orders),hide_index=True,width="stretch")
        ids=[o['id'] for o in orders];oid=st.selectbox('Order details',ids,format_func=lambda i:f"Order #{i} — {next(o['status'] for o in orders if o['id']==i)}");o=get_order(oid);st.json({'customer':o['customer'],'status':o['status'],'items':o['items'],'robot':o['robot_id'],'distance':o['route_distance']})
        c1,c2=st.columns(2)
        if c1.button('Fulfil selected order',type='primary'):
            try:result=execute_order(oid);st.success(f"Order completed by {result['robot_id']} · route {result['distance']} cells · inventory deducted once.");st.session_state['last_route']=result['route'];st.rerun()
            except Exception as e:st.error(str(e))
        if c2.button('Cancel selected pending order'):
            try:cancel_order(oid);st.success('Order cancelled.');st.rerun()
            except Exception as e:st.error(str(e))
    else:st.info('No orders have been submitted.')
    with st.expander('Read-only intelligent batch preview'):
        st.caption('Groups currently pending orders by priority and nearby/shared pick locations. Travel estimates compare separate trips against one combined picking tour. This preview does not reserve additional stock, create tasks, or modify orders.')
        batch_capacity=st.slider('Maximum orders per batch',1,8,3,key='batch_capacity')
        if st.button('Preview pending order batches',key='preview_order_batches'):
            st.session_state['order_batch_preview']=preview_order_batches(max_orders=batch_capacity)
        batch_preview=st.session_state.get('order_batch_preview')
        if batch_preview:
            if batch_preview['batches']:
                st.dataframe(pd.DataFrame([{'Orders':', '.join(f"#{o['id']} ({o['priority']})" for o in b['orders']),'Robot estimate':b['batch_robot'],'Pick cells':len(b['pick_cells']),'Separate trips':b['individual_trips'],'Batch trips':b['batch_trips'],'Separate distance':b['individual_distance'],'Batch distance':b['batch_distance'],'Distance difference (cells)':b['distance_delta']} for b in batch_preview['batches']]),hide_index=True,width='stretch')
            else:st.info('No pending orders are available to preview.')
elif page=='Robot Simulation':
    state=simulation_state();heading('Robot Simulation',f"Live warehouse digital twin · {state['status']} · tick {state['tick']} · movement and order work only advance while RUNNING.")
    a,b,c,d,e=st.columns(5)
    if a.button('▶ Start Simulation',type='primary',disabled=state['status']=='RUNNING'):start_simulation();st.rerun()
    if b.button('⏸ Pause',disabled=state['status']!='RUNNING'):pause_simulation();st.rerun()
    if c.button('↻ Resume',disabled=state['status']!='PAUSED'):resume_simulation();st.rerun()
    if d.button('Reset Simulation'):reset_simulation();st.rerun()
    speed=e.selectbox('Speed',[0.5,1.0,2.0,4.0],index=[0.5,1.0,2.0,4.0].index(float(state['speed'])),format_func=lambda v:f'{v:g}×')
    if speed!=state['speed']:set_simulation_speed(speed)
    x1,x2,x3=st.columns(3)
    if x1.button('＋ Add Random Order'):
        try:oid=create_random_order();st.success(f'Created order #{oid}; it waits safely while simulation is stopped.')
        except Exception as exc:st.error(str(exc))
    if x2.button('＋ Add Robot'):
        try:st.success(f'Added {add_robot()}')
        except Exception as exc:st.warning(str(exc))
    with x3.form('add_dynamic_obstacle'):
        cell=st.selectbox('Obstacle cell (column, row)',[(x,y) for y in range(ROWS) for x in range(COLS)],format_func=lambda p:f'{p[0]}, {p[1]}')
        if st.form_submit_button('Add Obstacle'):
            try:add_obstacle(*cell);st.success(f'Obstacle added at {cell}; robots replan on their next tick.')
            except Exception as exc:st.error(str(exc))
    dyn=list_dynamic_obstacles()
    if dyn:
        with st.form('remove_dynamic_obstacle'):
            cell=st.selectbox('User-added obstacle',dyn,format_func=lambda p:f'{p[0]}, {p[1]}')
            if st.form_submit_button('Remove Obstacle'):remove_obstacle(*cell);st.rerun()
    with st.expander('Failure & recovery scenarios (simulated)'):
        robots_now=robot_snapshots()
        if robots_now:
            selected_robot=st.selectbox('Robot for a failure scenario',[r['robot_id'] for r in robots_now],key='failure_robot')
            robot_now=next(r for r in robots_now if r['robot_id']==selected_robot)
            if robot_now['state']=='OFFLINE':
                if st.button('Restore robot to service',key='restore_robot'):
                    try:set_robot_availability(selected_robot,True);st.success(f'{selected_robot} is available again.');st.rerun()
                    except Exception as exc:st.error(str(exc))
            elif robot_now['state']=='IDLE' and robot_now['status']=='AVAILABLE':
                c1,c2=st.columns(2)
                with c1:
                    if st.button('Mark robot temporarily unavailable',key='disable_robot'):
                        try:set_robot_availability(selected_robot,False);st.success(f'{selected_robot} is offline.');st.rerun()
                        except Exception as exc:st.error(str(exc))
                with c2:
                    test_battery=st.slider('Test battery level',0,100,10,key=f'failure_battery_{selected_robot}')
                    if st.button('Apply low-battery scenario',key='apply_battery_scenario'):
                        try:set_robot_battery(selected_robot,test_battery);st.success('Battery level changed for this simulation. Start or resume the twin to observe the charging response.')
                        except Exception as exc:st.error(str(exc))
            else:st.caption('Availability and battery faults can only be injected into an idle robot, so active work is never silently abandoned.')
        active_picks=[o for o in order_board() if o['simulation_phase']=='PICKING' and int(o['picked_count'])==0]
        if active_picks:
            order_id=st.selectbox('Order with no completed picks',[o['id'] for o in active_picks],format_func=lambda oid:f"Order #{oid} · robot {next(o['robot_id'] for o in active_picks if o['id']==oid)}",key='unavailable_product_order')
            selected_job=next(o for o in active_picks if o['id']==order_id)
            reassign_col,failure_col=st.columns(2)
            if reassign_col.button('Take robot offline and reassign',key='reassign_pre_pick_job',disabled=int(selected_job.get('pick_wait_ticks',0))>0,help='Only enabled before the robot begins its first pick. A safe idle replacement must be available.'):
                try:
                    result=reassign_unstarted_job(selected_job['robot_id'])
                    st.success(f"Order #{result['order_id']} reassigned from {result['previous_robot_id']} to {result['robot_id']}; the original robot is offline.")
                    st.rerun()
                except Exception as exc:st.error(str(exc))
            if failure_col.button('Simulate product unavailable at next pick',key='fail_unavailable_product'):
                try:
                    result=simulate_product_unavailable(order_id)
                    st.warning(f"Order #{result['order_id']} failed before a pick. No inventory was deducted; {result['robot_id']} was released.")
                    st.rerun()
                except Exception as exc:st.error(str(exc))
        else:st.caption('Product-unavailable recovery becomes available after a job is assigned and before its first pick.')
    @st.fragment(run_every=0.25 if state['status']=='RUNNING' else None)
    def live_twin():
        if simulation_state()['status']=='RUNNING':tick_simulation(min_interval=SIM_STEP_SECONDS)
        st.plotly_chart(warehouse_plot(st.session_state.get('last_route')),width='stretch',key='live_warehouse')
        robots=robot_snapshots();cols=st.columns(max(1,len(robots)))
        for col,r in zip(cols,robots):col.metric(f"{r['robot_id']} · {r['state']}",f"{r['battery_pct']:.0f}% battery",f"{r['display_x']:.2f}, {r['display_y']:.2f} · {r['total_distance']} cells")
        active=[r for r in robots if r['current_job_id'] is not None]
        if active:
            st.subheader('Picking task & virtual gripper')
            st.caption('The gripper and product handling are simulated. Stock is deducted transactionally at the pick event, not by the visual animation.')
            details=[]
            for r in active:
                details.append({'Robot':r['robot_id'],'Order':f"#{r['order_id']}",'Task phase':r['phase'],'Gripper':'Closing / confirming pick' if r['state']=='PICKING' else 'Open / travelling','Picked units':r['completed_picks'],'Destination':f"({r['destination_x']}, {r['destination_y']})" if r['destination_x'] is not None else '—','ETA (simulated seconds)':round(r['eta_seconds'],1)})
            st.dataframe(pd.DataFrame(details),hide_index=True,width='stretch')
        board=order_board()
        st.subheader('Live order processing board')
        if board:st.dataframe(pd.DataFrame(board).head(12),hide_index=True,width='stretch')
        else:st.info('Create an order, then start the simulation to watch autonomous fulfilment.')
        with st.expander('Persisted activity log',expanded=True):
            events=recent_activity(12)
            if events:st.dataframe(pd.DataFrame(events),hide_index=True,width='stretch')
            else:st.caption('Warehouse events will appear here.')
        return None
    live_twin()
    st.caption('Existing manual fulfilment remains available from Customer Orders. The autonomous digital twin is opt-in and uses the same inventory/order records.')
elif page=='Route Optimisation':
    heading('Route Optimisation','A* grid navigation with a nearest-neighbour multi-stop heuristic; it is practical, not globally optimal.')
    products=list_products();robots=robot_snapshots();ids=st.multiselect('Select products to pick', [p['id'] for p in products],format_func=lambda i:next(p['name'] for p in products if p['id']==i));mode=st.radio('Route planning mode',['Single robot','Coordinated multi-robot'],horizontal=True,key='route_mode')
    selected_products=[p for p in products if p['id'] in ids];dynamic_blocked=OBSTACLES|set(list_dynamic_obstacles())
    if mode=='Coordinated multi-robot':
        available=[r for r in robots if r['status']=='AVAILABLE' and r['state']=='IDLE' and r['current_job_id'] is None]
        robot_ids=st.multiselect('Participating available robots',[r['robot_id'] for r in available],default=[r['robot_id'] for r in available],key='coordinated_robots')
        priority=st.selectbox('Planning priority',['NORMAL','LOW','HIGH','URGENT'],key='coordinated_route_priority',help='Priority orders the preview planning sequence. It does not assign or execute a persistent task.')
        if st.button('Calculate coordinated routes',type='primary'):
            if not selected_products:st.warning('Select at least one product destination.')
            elif not robot_ids:st.warning('Select at least one idle, available robot.')
            else:
                planning_robots=[{'robot_id':r['robot_id'],'position':(r['x'],r['y']),'available':True,'status':r['state'],'battery_pct':r['battery_pct'],'priority':priority} for r in available if r['robot_id'] in robot_ids]
                participating={r['robot_id'] for r in planning_robots}
                occupied={(r['x'],r['y']) for r in robots if r['robot_id'] not in participating}
                planning_blocked=dynamic_blocked|occupied
                destinations=[{'id':p['id'],'name':p['name'],'cell':(p['x'],p['y'])} for p in selected_products]
                result=plan_coordinated_routes(planning_robots,destinations,planning_blocked)
                st.session_state['coordinated_route_result']=result
        coordinated=st.session_state.get('coordinated_route_result')
        if coordinated:
            st.subheader('Coordinated route preview')
            st.caption('Distinct product locations are allocated greedily using A* leg distance; each assigned tour uses the existing nearest-neighbour optimizer. Routes reserve cells by timestep and are replanned around earlier reservations when possible. This preview does not create or change orders.')
            route_rows=[]
            for planned in coordinated['routes']:
                product_names={p['id']:p['name'] for p in selected_products}
                route_rows.append({'Robot':planned['robot_id'],'Priority':planned.get('priority'),'Status':planned['status'],'Battery':f"{next(r['battery_pct'] for r in robots if r['robot_id']==planned['robot_id']):.0f}%",'Assigned products':', '.join(product_names.get(v,str(v)) for v in planned['assigned_destinations']) or 'None','Destination':planned['destination'],'Route distance (cells)':planned['distance'],'Wait steps':planned.get('wait_steps',0),'Replans':planned.get('replans',0),'Route progress':f"{len(planned['path'])-1} time steps" if planned['path'] else 'No safe route','Route':planned['path']})
            if route_rows:st.dataframe(pd.DataFrame(route_rows),hide_index=True,width='stretch')
            if coordinated['routes']:st.plotly_chart(warehouse_plot(routes=coordinated['routes']),width='stretch',key='coordinated_routes_plot')
            if coordinated['assignments']:st.dataframe(pd.DataFrame(coordinated['assignments']),hide_index=True,width='stretch')
            if coordinated['conflicts']:
                st.warning('Route conflicts detected or resolved during replanning.')
                st.dataframe(pd.DataFrame(coordinated['conflicts']),hide_index=True,width='stretch')
            else:st.success('No shared-cell or head-on movement conflicts remain in the proposed routes.')
            if coordinated['unreachable']:st.error('Unreachable product destinations:');st.dataframe(pd.DataFrame(coordinated['unreachable']),hide_index=True,width='stretch')
            if coordinated['excluded_robots']:st.info('Unavailable robots excluded: '+', '.join(r['robot_id'] for r in coordinated['excluded_robots']))
    else:
        robot_ids=[r['robot_id'] for r in robots]
        robot=st.selectbox('Starting robot',robot_ids,format_func=lambda rid:(lambda r:f"{rid} at ({r['x']}, {r['y']}) · {r['state']}")(next(item for item in robots if item['robot_id']==rid)))
        selected_robot=next(r for r in robots if r['robot_id']==robot);start=(selected_robot['x'],selected_robot['y']);stops=[(p['x'],p['y']) for p in selected_products]
        occupied={(r['x'],r['y']) for r in robots if r['robot_id']!=robot}
        occupied|={(r['move_target_x'],r['move_target_y']) for r in robots if r['robot_id']!=robot and r['move_target_x'] is not None and r['move_progress']<1}
        route_blocked=dynamic_blocked|occupied
        if st.button('Calculate routes'):
            if not stops:st.warning('Select at least one product location.')
            else:
                result=optimise_stops(start,stops,PACKING,route_blocked);st.session_state['route_calc']=result
                st.session_state['route_calc_start']=start;st.session_state['route_calc_blocked']=route_blocked
        result=st.session_state.get('route_calc')
        if result:
            if result['path']:
                baseline=result['baseline_distance'];smart=result['distance'];st.write(f"**Baseline sequential:** {baseline} cells · **Nearest-neighbour optimized:** {smart} cells · Estimated travel at 1 cell/s: {smart:.1f} seconds. Baseline preserves the selected product order; the heuristic reorders stops.")
                st.plotly_chart(warehouse_plot(result['path']),width='stretch')
                st.write('Optimized stop order:',result['order'])
                route_start=tuple(st.session_state.get('route_calc_start',start));route_blocks=set(st.session_state.get('route_calc_blocked',route_blocked))
                comparison=compare_routes(route_start,stops,PACKING,route_blocks)
                st.subheader('Same-start, same-stops route strategy comparison')
                st.caption('Exact A* stop-order search checks every stop order only up to six locations. Larger tours use the nearest-neighbour A* heuristic and are not labeled globally optimal.')
                st.dataframe(pd.DataFrame([{k:v for k,v in value.items() if k not in ('path','order')}|{'strategy':name} for name,value in comparison['strategies'].items() if value['path']],),hide_index=True,width='stretch')
                st.subheader('Shortest path vs observed-congestion-aware route')
                st.caption('Both routes use the same start, stop order, destination, and current occupied/blocked cells. The second route adds a soft cost from actual waiting and reroute events recorded in the last 24 hours; it is an explainable heuristic, not a trained congestion predictor. Travel seconds use the existing 1-cell/second simulation estimate.')
                congestion_counts=observed_cell_congestion(window_hours=24)
                congestion_routes=compare_congestion_routes(route_start,result['order'],PACKING,route_blocks,congestion_counts,cells_per_second=1.0)
                congestion_rows=[]
                chart_routes=[]
                for label,planned in congestion_routes.items():
                    congestion_rows.append({'Strategy':label,'Distance (cells)':planned['distance'],'Estimated travel (s)':round(planned['estimated_seconds'],1) if planned['estimated_seconds'] is not None else None,'Observed-event cost':round(planned['observed_penalty'],1) if planned['observed_penalty'] is not None else None})
                    if planned['path']:chart_routes.append({'robot_id':'R-01' if label=='Shortest path' else 'R-02','path':planned['path']})
                st.dataframe(pd.DataFrame(congestion_rows),hide_index=True,width='stretch')
                if chart_routes:st.plotly_chart(warehouse_plot(routes=chart_routes),width='stretch',key='congestion_route_comparison')
                if not congestion_counts:st.info('No waiting or reroute events were recorded in the last 24 hours, so the congestion-aware cost currently has no observed hotspot penalties.')
            else:st.error('No valid route exists to one or more selected destinations.')
elif page=='Performance Analytics':
    heading('Performance Analytics','Metrics are computed from persisted simulation and order records. These are prototype simulation results, not Amazon operating statistics.')
    s=summary();stats=live_metrics();fleet=robot_snapshots();utilization=sum(r['utilization_pct'] for r in fleet)/len(fleet) if fleet else 0
    metric_row([('Orders received',len(list_orders())),('Completed',s['completed']),('Open',s['pending']),('Completed today',stats['throughput'])])
    metric_row([('Average fulfilment',f"{s['avg_seconds']:.2f}s"),('Robot travel',f"{s['distance']:.0f} cells"),('Fleet utilization',f'{utilization:.1f}%'),('Detections recorded',s['detections'])])
    twin_metrics=digital_twin_metrics()
    metric_row([('Active robots',twin_metrics['active_robots']),('Completed orders',twin_metrics['completed_orders']),('Pending orders',twin_metrics['pending_orders']),('Average fulfilment',f"{twin_metrics['average_fulfilment_seconds']:.2f}s")])
    metric_row([('Robot utilization',f"{twin_metrics['robot_utilization_pct']:.1f}%"),('Average travel / order',f"{twin_metrics['average_travel_distance']:.1f} cells"),('Blocked-route events',twin_metrics['blocked_route_events']),('Task reassignments',twin_metrics['task_reassignments'])])
    st.caption('These digital-twin metrics are calculated from local robot, fulfilment, order, and activity records. Average travel is per completed fulfilment record; utilization is busy simulator ticks divided by recorded busy plus idle ticks.')
    trend=order_trend();stock=category_stock();a,b=st.columns(2)
    with a:
        st.subheader('Daily fulfilment trend')
        if trend:st.plotly_chart(px.line(pd.DataFrame(trend),x='day',y=['orders','completed'],markers=True),width="stretch")
        else:st.info('Order data appears here after order creation.')
    with b:
        st.subheader('Inventory by category')
        if stock:st.plotly_chart(px.bar(pd.DataFrame(stock),x='category',y='units',color='category'),width="stretch")
        else:st.info('No inventory found.')
    st.subheader('Robot utilization')
    if fleet:
        utilization_frame=pd.DataFrame([{'robot_id':r['robot_id'],'utilization_pct':r['utilization_pct'],'state':r['state']} for r in fleet])
        utilization_chart=px.bar(utilization_frame,x='robot_id',y='utilization_pct',color='state',range_y=[0,100],labels={'robot_id':'Robot','utilization_pct':'Busy ticks (%)','state':'Current state'},title='Share of recorded simulator ticks spent busy')
        st.plotly_chart(utilization_chart,width='stretch',key='robot_utilization_chart')
    st.subheader('Congestion data readiness')
    congestion=congestion_data_snapshot()
    st.info(congestion['message'])
    metric_row([('Traffic observations',congestion['observations']),('Waiting events',congestion['event_totals']['robot_waiting']),('Reroutes',congestion['event_totals']['route_recalculated']),('Labelled outcomes',congestion['labeled_outcomes'])])
    if congestion['regions']:st.dataframe(pd.DataFrame(congestion['regions']),hide_index=True,width='stretch')
    st.subheader('Baseline vs SmartFulfill simulated experiment')
    st.caption('Reproducible local simulation using the current warehouse map, the same sampled product locations and obstacles for each strategy. These are prototype results, not real-world or Amazon statistics.')
    seed=st.number_input('Experiment seed',min_value=0,value=42,step=1);count=st.slider('Scenarios',3,30,12)
    if st.button('Run reproducible experiment'):
        try:st.session_state['experiment_result']=run_reproducible_experiment(seed,count);st.success('Experiment completed; result is reproducible and has not changed orders or stock.')
        except Exception as exc:st.error(str(exc))
    exp=st.session_state.get('experiment_result')
    if exp:
        st.dataframe(pd.DataFrame([{'strategy':k,**v} for k,v in exp['summary'].items()]),hide_index=True,width='stretch')
        if st.button('Save experiment result to activity history'):save_experiment(exp);st.success('Experiment result saved.');st.rerun()
    saved=list_experiments(10)
    if saved:st.caption(f"Persisted experiment runs: {len(saved)} most recent shown");st.dataframe(pd.DataFrame([{ 'id':r['id'],'seed':r['seed'],'scenarios':r['scenario_count'],'created_at':r['created_at']} for r in saved]),hide_index=True,width='stretch')
    low=[p for p in list_products() if p['low_stock']]
    st.subheader('Low-stock alerts');st.warning(', '.join(f"{p['name']} ({p['quantity']} units)" for p in low) if low else 'No products below their configured threshold.')
elif page=='About the Project':
    heading('About SmartFulfill AI','Academic prototype demonstrating local warehouse automation concepts; not an official Amazon system.')
    st.markdown('''### Implemented in this prototype
- **Mobile robot coordination:** Two initial simulated robots with optional fleet expansion, inventory-aware locations, obstacle-aware grid navigation, battery charging, and virtual picking/packing.
- **Deep learning:** Optional pretrained YOLOv8n COCO detector with CPU inference. Model loading/download errors are surfaced; there are no fake detections. COCO-to-category mapping is narrow, and unmatched labels stay **Unknown**.
- **Warehouse data:** Local SQLite inventory, orders, task/simulation records, detection history, and fulfilment metrics.
- **Optimisation:** A* shortest-path routing between grid cells and a nearest-neighbour heuristic for multi-stop picking.
- **Inventory intelligence:** Seven-day moving-average forecasts and conservative reorder points from completed local order history; forecasts are withheld when fewer than five distinct demand days exist. All order history is prototype/simulated data.
- **Failure demonstrations:** Dynamic aisle blockage and rerouting, low-battery charging, idle-robot unavailability, and a pre-pick unavailable-product fault that preserves inventory.

### Case-study context
Amazon publicly describes mobile drive units that transport inventory and computer-vision-assisted robotic systems. This project models only simplified ideas—grid navigation, inventory lookup, order coordination, and detection-assisted identification. It does not reproduce proprietary systems, connect to Amazon, or control real hardware.

### AWS extension ideas (not implemented)
S3 could store image datasets and artifacts; EC2 could host a service; RDS could replace SQLite; SageMaker could manage custom training and endpoints; and IoT Core could support device messaging. None is required or used by this local application.

### Research limitations
The bundled detector is pretrained on COCO, not warehouse SKUs. The bounded 64-image SKU-110K validation sample measures class-agnostic object localization only and does not recognize individual SKUs. Robot movement, picking, order demand, and replenishment forecasts are simulations or local prototype records. The forecast requires five distinct demand days and is not a substitute for a business demand feed. The nearest-neighbour route is a heuristic and does not guarantee a globally shortest multi-stop tour. Simulation comparisons are not real-world productivity claims.''')
