import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.database import init_db,transaction
from backend.warehouse_service import ensure_robots
from backend.inventory_service import add_product
import csv
ROOT=Path(__file__).resolve().parents[1]
init_db();ensure_robots()
with transaction() as c: existing=c.execute('SELECT COUNT(*) FROM products').fetchone()[0]
if not existing:
    with (ROOT/'data/products.csv').open(newline='',encoding='utf-8') as f:
        for r in csv.DictReader(f):add_product(r['name'],r['category'],r['sku'],int(r['quantity']),r['shelf'],int(r['x']),int(r['y']),float(r['unit_weight']),int(r['low_stock_threshold']))
print('Database ready. Existing user data is preserved; sample inventory is inserted only when products table is empty.')
