from robotics.route_comparison import compare_routes
from robotics.experiments import run_reproducible_experiment
from robotics.warehouse_map import STARTS,PACKING,OBSTACLES

def test_exact_route_comparison_is_no_worse_than_heuristics():
    result=compare_routes(STARTS['R-01'],[(2,2),(5,3),(7,7)],PACKING,OBSTACLES)
    strategies=result['strategies'];exact=strategies['Exact A* stop-order search']
    assert exact['path']
    assert exact['distance']<=strategies['Sequential A*']['distance']
    assert exact['distance']<=strategies['Nearest neighbour + A*']['distance']

def test_experiment_seed_is_reproducible():
    a=run_reproducible_experiment(seed=99,scenario_count=3)
    b=run_reproducible_experiment(seed=99,scenario_count=3)
    assert a['scenarios']==b['scenarios']
    assert a['summary']==b['summary']
