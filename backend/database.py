import sqlite3
import re
from contextlib import contextmanager
from pathlib import Path
from config import DB_PATH
from backend.cloud_config import get_config
_startup_recovered=False
SCHEMA='''
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, category TEXT NOT NULL, sku TEXT NOT NULL UNIQUE, unit_weight REAL NOT NULL DEFAULT 0 CHECK(unit_weight>=0), low_stock_threshold INTEGER NOT NULL DEFAULT 5 CHECK(low_stock_threshold>=0), created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS inventory(product_id INTEGER PRIMARY KEY REFERENCES products(id) ON DELETE CASCADE, quantity INTEGER NOT NULL CHECK(quantity>=0), shelf TEXT NOT NULL, x INTEGER NOT NULL, y INTEGER NOT NULL, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY AUTOINCREMENT, customer TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('PENDING','PROCESSING','PICKING','PACKED','COMPLETED','FAILED','CANCELLED')), created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, completed_at TEXT, robot_id TEXT, route_distance REAL NOT NULL DEFAULT 0, fulfilment_seconds REAL);
CREATE TABLE IF NOT EXISTS order_items(id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE, product_id INTEGER NOT NULL REFERENCES products(id), quantity INTEGER NOT NULL CHECK(quantity>0), deducted INTEGER NOT NULL DEFAULT 0 CHECK(deducted IN(0,1)), UNIQUE(order_id,product_id));
CREATE TABLE IF NOT EXISTS robots(robot_id TEXT PRIMARY KEY, x INTEGER NOT NULL, y INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'AVAILABLE', total_distance REAL NOT NULL DEFAULT 0, completed_picks INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS picking_tasks(id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER NOT NULL REFERENCES orders(id), robot_id TEXT NOT NULL REFERENCES robots(robot_id), status TEXT NOT NULL, current_stop INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS simulation_runs(id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER REFERENCES orders(id), mode TEXT NOT NULL, distance REAL NOT NULL, movements INTEGER NOT NULL, seconds REAL NOT NULL, completed INTEGER NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS detection_history(id INTEGER PRIMARY KEY AUTOINCREMENT, model_name TEXT NOT NULL, detected_class TEXT NOT NULL, confidence REAL NOT NULL, inference_ms REAL NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS fulfilment_metrics(id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER NOT NULL UNIQUE REFERENCES orders(id), robot_id TEXT, distance REAL NOT NULL, elapsed_seconds REAL NOT NULL, pick_count INTEGER NOT NULL, completed INTEGER NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
-- SmartFulfill 2.0 additive simulation tables. Existing business tables are not rebuilt.
CREATE TABLE IF NOT EXISTS simulation_state(id INTEGER PRIMARY KEY CHECK(id=1), status TEXT NOT NULL DEFAULT 'STOPPED' CHECK(status IN('STOPPED','PAUSED','RUNNING')), speed REAL NOT NULL DEFAULT 1 CHECK(speed IN(0.5,1,2,4)), tick INTEGER NOT NULL DEFAULT 0, seed INTEGER NOT NULL DEFAULT 42, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS robot_runtime(robot_id TEXT PRIMARY KEY REFERENCES robots(robot_id) ON DELETE CASCADE, state TEXT NOT NULL DEFAULT 'IDLE', battery_pct REAL NOT NULL DEFAULT 100 CHECK(battery_pct BETWEEN 0 AND 100), current_job_id INTEGER, destination_x INTEGER, destination_y INTEGER, move_target_x INTEGER, move_target_y INTEGER, move_progress REAL NOT NULL DEFAULT 0 CHECK(move_progress BETWEEN 0 AND 1), route_json TEXT NOT NULL DEFAULT '[]', route_index INTEGER NOT NULL DEFAULT 0, trail_json TEXT NOT NULL DEFAULT '[]', idle_ticks INTEGER NOT NULL DEFAULT 0, busy_ticks INTEGER NOT NULL DEFAULT 0, distance_moved REAL NOT NULL DEFAULT 0, eta_seconds REAL NOT NULL DEFAULT 0, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS simulation_jobs(id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER NOT NULL UNIQUE REFERENCES orders(id), picking_task_id INTEGER NOT NULL UNIQUE REFERENCES picking_tasks(id), robot_id TEXT NOT NULL REFERENCES robots(robot_id), phase TEXT NOT NULL CHECK(phase IN('PICKING','TO_PACKING','TO_DISPATCH','RETURNING','COMPLETED','FAILED')), stops_json TEXT NOT NULL, route_json TEXT NOT NULL, route_index INTEGER NOT NULL DEFAULT 0, pick_wait_ticks INTEGER NOT NULL DEFAULT 0, start_distance REAL NOT NULL DEFAULT 0, baseline_distance REAL NOT NULL DEFAULT 0, distance_travelled REAL NOT NULL DEFAULT 0, elapsed_seconds REAL NOT NULL DEFAULT 0, created_tick INTEGER NOT NULL DEFAULT 0, picked_count INTEGER NOT NULL DEFAULT 0, estimated_seconds REAL NOT NULL DEFAULT 0, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, completed_at TEXT);
CREATE TABLE IF NOT EXISTS dynamic_obstacles(x INTEGER NOT NULL, y INTEGER NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(x,y));
CREATE TABLE IF NOT EXISTS activity_log(id INTEGER PRIMARY KEY AUTOINCREMENT, event_type TEXT NOT NULL, message TEXT NOT NULL, order_id INTEGER REFERENCES orders(id) ON DELETE SET NULL, robot_id TEXT, details_json TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS order_runtime(order_id INTEGER PRIMARY KEY REFERENCES orders(id) ON DELETE CASCADE, priority TEXT NOT NULL DEFAULT 'NORMAL' CHECK(priority IN('LOW','NORMAL','HIGH','URGENT')), lifecycle TEXT NOT NULL DEFAULT 'PLACED' CHECK(lifecycle IN('PLACED','VALIDATED','QUEUED','PICKING','PACKING','DISPATCHED','COMPLETED','CANCELLED','FAILED')));
CREATE TABLE IF NOT EXISTS experiment_results(id INTEGER PRIMARY KEY AUTOINCREMENT, seed INTEGER NOT NULL, scenario_count INTEGER NOT NULL, scenarios_json TEXT NOT NULL, results_json TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);
CREATE INDEX IF NOT EXISTS idx_items_order ON order_items(order_id);
CREATE INDEX IF NOT EXISTS idx_products_category ON products(category);
CREATE INDEX IF NOT EXISTS idx_activity_recent ON activity_log(id DESC);
CREATE INDEX IF NOT EXISTS idx_simjobs_phase ON simulation_jobs(phase,robot_id);
'''

def connect(path=None):
    if path is None:
        cfg=get_config(service='database')
        if cfg.database_backend=='postgres':
            from backend.postgres_support import connect as postgres_connect
            return postgres_connect(cfg.database_url)
    p=Path(path or DB_PATH); p.parent.mkdir(parents=True,exist_ok=True)
    con=sqlite3.connect(str(p), timeout=15); con.row_factory=sqlite3.Row; con.execute('PRAGMA foreign_keys=ON'); return con

def _postgres_schema():
    clean=re.sub(r'(?m)^\s*--.*$', '', SCHEMA)
    statements=[part.strip() for part in clean.split(';') if part.strip() and not part.strip().upper().startswith('PRAGMA')]
    priority=['products','inventory','orders','robots','order_items','picking_tasks','simulation_runs',
              'detection_history','fulfilment_metrics','simulation_state','robot_runtime','simulation_jobs',
              'dynamic_obstacles','activity_log','order_runtime','experiment_results']
    tables={};other=[]
    for stmt in statements:
        match=re.match(r'CREATE TABLE IF NOT EXISTS\s+([a-z_]+)',stmt,re.I)
        if match:tables[match.group(1).lower()]=stmt
        else:other.append(stmt)
    ordered=[tables[name] for name in priority if name in tables]
    ordered.extend(stmt for name,stmt in tables.items() if name not in priority)
    ordered=[re.sub(r'\bid INTEGER PRIMARY KEY AUTOINCREMENT\b','id BIGSERIAL PRIMARY KEY',stmt,flags=re.I) for stmt in ordered]
    ordered=[re.sub(r'\bINTEGER\b','BIGINT',stmt,flags=re.I) for stmt in ordered]
    ordered=[re.sub(r'\bREAL\b','DOUBLE PRECISION',stmt,flags=re.I) for stmt in ordered]
    ordered=[re.sub(r'\b(created_at|updated_at|completed_at) TEXT\b',r'\1 TIMESTAMPTZ',stmt,flags=re.I) for stmt in ordered]
    return ';\n'.join(ordered+other)

def init_db(path=None):
    con=connect(path)
    try:
        if path is None and get_config(service='database').database_backend=='postgres':
            con.executescript(_postgres_schema())
        else:
            con.executescript(SCHEMA)
        con.execute("INSERT OR IGNORE INTO simulation_state(id,status) VALUES(1,'STOPPED')")
        con.execute("INSERT OR IGNORE INTO robot_runtime(robot_id,state,battery_pct) SELECT robot_id,'IDLE',100 FROM robots")
        con.execute("""INSERT OR IGNORE INTO order_runtime(order_id,priority,lifecycle)
            SELECT id,'NORMAL',CASE status WHEN 'COMPLETED' THEN 'COMPLETED' WHEN 'CANCELLED' THEN 'CANCELLED' WHEN 'FAILED' THEN 'FAILED' WHEN 'PICKING' THEN 'PICKING' WHEN 'PACKED' THEN 'PACKING' WHEN 'PROCESSING' THEN 'VALIDATED' ELSE 'PLACED' END FROM orders""")
        con.commit()
    except Exception:
        con.rollback(); raise
    finally: con.close()

def recover_simulation_after_restart(path=None):
    """Pause a previously running simulation once per process; never rewind work."""
    global _startup_recovered
    if _startup_recovered:return
    target=Path(path or DB_PATH).resolve()
    if target==Path(DB_PATH).resolve():
        con=connect(path)
        try:
            con.execute('BEGIN IMMEDIATE')
            row=con.execute("SELECT status FROM simulation_state WHERE id=1").fetchone()
            if row and row['status']=='RUNNING':
                con.execute("UPDATE simulation_state SET status='PAUSED',updated_at=CURRENT_TIMESTAMP WHERE id=1")
                con.execute("INSERT INTO activity_log(event_type,message,details_json) VALUES('simulation_recovered','Simulation paused safely after application restart','{}')")
            con.commit()
        except Exception:
            con.rollback(); raise
        finally:con.close()
    _startup_recovered=True

from contextlib import contextmanager
@contextmanager
def transaction(path=None):
    con=connect(path)
    try:
        con.execute('BEGIN IMMEDIATE'); yield con; con.commit()
    except Exception:
        con.rollback(); raise
    finally: con.close()
