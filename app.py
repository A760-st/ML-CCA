import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import streamlit as st
import pandas as pd
import plotly.express as px
from dashboard.styles import CSS
from backend.database import init_db,connect,transaction
from backend.inventory_service import list_products,add_product,update_stock,edit_product,delete_product
from backend.order_service import create_order,list_orders,get_order,cancel_order
from backend.fulfilment_engine import execute_order
from backend.analytics_service import summary,order_trend,category_stock,metrics
from backend.warehouse_service import list_robots,ensure_robots
from robotics.warehouse_map import ROWS,COLS,PACKING,DISPATCH,OBSTACLES,STARTS,PICKING_STATIONS,CHARGING_STATIONS,ENTRANCES
from robotics.astar import astar,path_length
from robotics.route_optimizer import optimise_stops
from robotics.simulation_service import (simulation_state,start_simulation,pause_simulation,resume_simulation,reset_simulation,set_simulation_speed,tick_simulation,robot_snapshots,order_board,live_metrics,create_random_order,add_obstacle,remove_obstacle,add_robot,list_dynamic_obstacles)
from robotics.route_comparison import compare_routes
from robotics.experiments import run_reproducible_experiment,save_experiment,list_experiments
from backend.activity_service import recent_activity
from config import CUSTOM_DETECTOR_PATH
init_db()
ensure_robots()
from backend.database import recover_simulation_after_restart
recover_simulation_after_restart()
st.set_page_config(page_title='SmartFulfill AI',page_icon='📦',layout='wide');st.markdown(CSS,unsafe_allow_html=True)
NAV=['Warehouse Overview','AI Product Detection','Inventory Management','Customer Orders','Robot Simulation','Route Optimisation','Performance Analytics','About the Project']
with st.sidebar:
    st.markdown('# SmartFulfill AI');st.caption('INTELLIGENT WAREHOUSE OPERATIONS'); page=st.radio('Navigation',NAV);st.divider();st.caption('Local simulation · SQLite · CPU inference')
def heading(title,sub):st.title(title);st.caption(sub)
def metric_row(values):
    cols=st.columns(len(values))
    for col,(label,value) in zip(cols,values):col.metric(label,value)
def warehouse_plot(route=None):
    route=set(route or []); xs=[];ys=[];colors=[];symbols=[];texts=[]
    for y in range(ROWS):
        for x in range(COLS):
            p=(x,y);xs.append(x);ys.append(y)
            if p in OBSTACLES:colors.append('#26374a');symbols.append('square');texts.append('Obstacle')
            elif p==PACKING:colors.append('#16a085');symbols.append('diamond');texts.append('Packing station')
            elif p in route:colors.append('#54a6ff');symbols.append('circle');texts.append('Optimised path')
            elif p in [(r['x'],r['y']) for r in list_products()]:colors.append('#e9a23b');symbols.append('square');texts.append('Storage location')
            else:colors.append('#dce5ef');symbols.append('square');texts.append('Aisle')
    import plotly.graph_objects as go
    fig=go.Figure(go.Scatter(x=xs,y=ys,mode='markers',text=texts,hovertemplate='%{text}<extra></extra>',marker={'size':13,'color':colors,'symbol':symbols,'line':{'width':0.4,'color':'white'}},name='Warehouse'))
    for pts,label,color,symbol in [(PICKING_STATIONS,'Picking station','#7c3aed','triangle-up'),(CHARGING_STATIONS,'Charging','#22c55e','hexagon'),([DISPATCH],'Dispatch','#f97316','star'),(ENTRANCES,'Entry / exit','#06b6d4','circle')]:
        fig.add_scatter(x=[p[0] for p in pts],y=[p[1] for p in pts],mode='markers',name=label,marker={'size':18,'color':color,'symbol':symbol})
    for obstacle in list_dynamic_obstacles():xs.append(obstacle[0]);ys.append(obstacle[1])
    if list_dynamic_obstacles():fig.add_scatter(x=[p[0] for p in list_dynamic_obstacles()],y=[p[1] for p in list_dynamic_obstacles()],mode='markers',name='Dynamic obstacle',marker={'size':18,'color':'#111827','symbol':'x'})
    robots=robot_snapshots()
    for robot in robots:
        trail=robot['trail']
        if len(trail)>1:fig.add_scatter(x=[p[0] for p in trail],y=[p[1] for p in trail],mode='lines',name=f"{robot['robot_id']} trail",line={'color':'#60a5fa','width':2},opacity=.55,showlegend=False)
    fig.add_scatter(x=[r['display_x'] for r in robots],y=[r['display_y'] for r in robots],mode='markers+text',text=[f"{r['robot_id']} · {r['state']}" for r in robots],textposition='top center',name='Robots',marker={'size':21,'color':'#1664b5','symbol':'circle'})
    fig.update_layout(height=520,showlegend=True,legend=dict(orientation='h',y=1.02),plot_bgcolor='#f8fafc',paper_bgcolor='white',margin=dict(l=10,r=10,t=20,b=10),xaxis=dict(range=[-.5,COLS-.5],dtick=1,showgrid=True,gridcolor='#dfe7ef',title='Column'),yaxis=dict(range=[-.5,ROWS-.5],dtick=1,autorange='reversed',showgrid=True,gridcolor='#dfe7ef',title='Row',scaleanchor='x'))
    return fig
if page=='Warehouse Overview':
    heading('Warehouse Overview','Live status from the local SmartFulfill database and simulator.')
    s=summary();metric_row([('Inventory units',f"{s['units']:,}"),('Unique products',s['products']),('Open orders',s['pending']),('Completed orders',s['completed']),('Available robots',s['robots']),('Avg fulfilment',f"{s['avg_seconds']:.1f}s"),('Robot distance',f"{s['distance']:.0f} cells")])
    a,b=st.columns([1.7,1]);
    with a:st.subheader('Warehouse floor');st.plotly_chart(warehouse_plot(),width="stretch")
    with b:
        st.subheader('Recent order activity');orders=list_orders()
        if orders:st.dataframe(pd.DataFrame(orders).head(8)[['id','customer','status','item_count','created_at']],hide_index=True,width="stretch")
        else:st.info('No orders yet. Create one from Customer Orders.')
        st.caption('Detection benchmark results are available on the AI Product Detection page.')
elif page=='AI Product Detection':
    custom_available=CUSTOM_DETECTOR_PATH.exists()
    heading('AI Product Detection','Real YOLO inference on CPU. Model class names are shown as trained; no substitute detections are generated.')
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
    from ai.evaluation_jobs import DATASET_ROOT,job_status,start_dataset_load,start_model_evaluation
    st.subheader('Dataset & Model Evaluation')
    st.caption('SKU-110K is a one-class dense retail-object detection benchmark. The sample loader uses 64 images from the authors’ original validation split and downloads only those labeled images.')
    status=dataset_status(DATASET_ROOT);job=job_status();busy=job['status']=='running'
    info_col,button_col=st.columns([1.7,1])
    with info_col:
        st.markdown('**Dataset:** SKU-110K · **Class:** `object` (generic product box) · **Split:** validation')
        st.markdown(f"**Download status:** {status['status']} · **Labelled images:** {status.get('image_count',0)} · **Annotations:** {status.get('annotation_count',0):,}")
        st.caption('Academic and non-commercial use only. Attribute Goldman et al., CVPR 2019. Source: SKU-110K authors and FineDetection mirror.')
    with button_col:
        if st.button('Load Sample Dataset',disabled=busy or (status['ready'] and status['image_count']>=64),key='load_sku110k'):
            start_dataset_load(64);st.rerun()
        if st.button('Run Evaluation',disabled=busy or not status['ready'],type='primary',key='run_sku_eval'):
            start_model_evaluation(model_path);st.rerun()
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
        saved=load_saved_evaluation(DATASET_ROOT)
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
    @st.fragment(run_every=0.25 if state['status']=='RUNNING' else None)
    def live_twin():
        if simulation_state()['status']=='RUNNING':tick_simulation()
        st.plotly_chart(warehouse_plot(st.session_state.get('last_route')),width='stretch',key='live_warehouse')
        robots=robot_snapshots();cols=st.columns(max(1,len(robots)))
        for col,r in zip(cols,robots):col.metric(f"{r['robot_id']} · {r['state']}",f"{r['battery_pct']:.0f}% battery",f"{r['display_x']:.2f}, {r['display_y']:.2f} · {r['total_distance']} cells")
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
    products=list_products();ids=st.multiselect('Select products to pick', [p['id'] for p in products],format_func=lambda i:next(p['name'] for p in products if p['id']==i));robot=st.selectbox('Starting robot',list(STARTS),format_func=lambda r:f"{r} at {STARTS[r]}");start=STARTS[robot];stops=[(next(p for p in products if p['id']==i)['x'],next(p for p in products if p['id']==i)['y']) for i in ids]
    if st.button('Calculate routes'):
        if not stops:st.warning('Select at least one product location.')
        else:
            result=optimise_stops(start,stops,PACKING,OBSTACLES);st.session_state['route_calc']=result
    result=st.session_state.get('route_calc')
    if result:
        if result['path']:
            baseline=result['baseline_distance'];smart=result['distance'];st.write(f"**Baseline sequential:** {baseline} cells · **Nearest-neighbour optimized:** {smart} cells · Estimated travel at 1 cell/s: {smart:.1f} seconds. Baseline preserves the selected product order; the heuristic reorders stops.")
            st.plotly_chart(warehouse_plot(result['path']),width="stretch")
            st.write('Optimized stop order:',result['order'])
            comparison=compare_routes(start,stops,PACKING,OBSTACLES|set(list_dynamic_obstacles()))
            st.subheader('Same-start, same-stops route strategy comparison')
            st.caption('Exact A* stop-order search checks every stop order only up to six locations. Larger tours use the nearest-neighbour A* heuristic and are not labeled globally optimal.')
            st.dataframe(pd.DataFrame([{k:v for k,v in value.items() if k not in ('path','order')}|{'strategy':name} for name,value in comparison['strategies'].items() if value['path']],),hide_index=True,width='stretch')
        else:st.error('No valid route exists to one or more selected destinations.')
elif page=='Performance Analytics':
    heading('Performance Analytics','Metrics are computed from persisted simulation and order records. These are prototype simulation results, not Amazon operating statistics.')
    s=summary();metric_row([('Orders received',len(list_orders())),('Completed',s['completed']),('Open',s['pending']),('Average fulfilment',f"{s['avg_seconds']:.2f}s"),('Robot travel',f"{s['distance']:.0f} cells"),('Detections recorded',s['detections'])])
    trend=order_trend();stock=category_stock();a,b=st.columns(2)
    with a:
        st.subheader('Daily fulfilment trend')
        if trend:st.plotly_chart(px.line(pd.DataFrame(trend),x='day',y=['orders','completed'],markers=True),width="stretch")
        else:st.info('Order data appears here after order creation.')
    with b:
        st.subheader('Inventory by category')
        if stock:st.plotly_chart(px.bar(pd.DataFrame(stock),x='category',y='units',color='category'),width="stretch")
        else:st.info('No inventory found.')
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
- **Mobile robot coordination:** Two simulated robots, inventory-aware locations, obstacle-aware grid navigation, and virtual picking/packing.
- **Deep learning:** Optional pretrained YOLOv8n COCO detector with CPU inference. Model loading/download errors are surfaced; there are no fake detections. COCO-to-category mapping is narrow, and unmatched labels stay **Unknown**.
- **Warehouse data:** Local SQLite inventory, orders, task/simulation records, detection history, and fulfilment metrics.
- **Optimisation:** A* shortest-path routing between grid cells and a nearest-neighbour heuristic for multi-stop picking.

### Case-study context
Amazon publicly describes mobile drive units that transport inventory and computer-vision-assisted robotic systems. This project models only simplified ideas—grid navigation, inventory lookup, order coordination, and detection-assisted identification. It does not reproduce proprietary systems, connect to Amazon, or control real hardware.

### AWS extension ideas (not implemented)
S3 could store image datasets and artifacts; EC2 could host a service; RDS could replace SQLite; SageMaker could manage custom training and endpoints; and IoT Core could support device messaging. None is required or used by this local application.

### Research limitations
The bundled detector is pretrained on COCO, not warehouse SKUs. No labelled evaluation set is supplied, so accuracy, precision, recall, F1, and mAP are unmeasured. Robot movement and picking are deterministic simulations. The nearest-neighbour route is a heuristic and does not guarantee a globally shortest multi-stop tour. Simulation comparisons are not real-world productivity claims.''')
