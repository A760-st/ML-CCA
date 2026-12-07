# Testing report

## Automated tests executed

Command: `python -m pytest -q`  
Result: **10 passed** (0 failures) in 0.39 seconds in the build sandbox.

Coverage includes SQLite schema initialization; product creation and inventory persistence; positive and negative stock adjustment validation; order creation, insufficient inventory rejection, and pending-order cancellation; A* start-equals-goal, obstacle avoidance, and unreachable destinations; robot step progression; conservative COCO category mapping; invalid image rejection; integrated fulfilment with duplicate deduction prevention; and the explicitly unmeasured evaluation response when ground truth is absent.

## Integrated workflow verification

A manual Python integration scenario initialized the sample database, created a three-unit order across two products, allocated a robot, computed the route, completed the order, and asserted that stock decreased by precisely the ordered quantities. A second execution attempt against the completed order was rejected, and exactly one fulfilment metric row existed. The observed test run completed order 1 on R-01 with a route distance of 30 grid edges and 3 virtual picks. These are a single local simulator test result, not performance claims. The packaged database was then recreated as a clean starter database containing sample inventory.

## Application verification

All project Python files passed `python -m compileall -q .`. Streamlit was started in the sandbox; `http://localhost:8765/_stcore/health` returned HTTP 200 and the app root returned HTTP 200. Full dashboard browser navigation was not tested. The computer-vision inference path was **not run**: PyTorch, Ultralytics, and model weights were not installed/downloaded in this environment. The detector reports explicit setup/model errors and the non-vision application can still be used.

## Limitations

No labelled warehouse evaluation set is bundled, so detection precision, recall, F1, and mAP have not been measured. Tests do not exercise UI browser interaction, real CPU inference, Windows package installation, or stress/concurrency behavior. The project simulates robot movement and does not control physical hardware.
