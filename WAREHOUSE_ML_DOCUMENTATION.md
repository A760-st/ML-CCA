# Warehouse ML data readiness

## Congestion

The app now summarizes actual active robot density and logged `robot_waiting`, `route_recalculated`, and `obstacle_added` events by warehouse quadrant. The current event history is useful as feature data but does not label what congestion will occur at a future horizon. There is no trained classifier, held-out evaluation, calibrated probability, or congestion prediction shown. Once verified outcomes are collected, a chronological split can be used to assess a small CPU model without leaking future events.

## Demand

The existing moving-average forecast uses completed local order lines with `deducted=1`, zero-fills missing dates inside its fixed history window, and withholds advice until its minimum demand-day requirement is met. The Inventory Management page now offers a chronological held-out backtest with MAE, RMSE, bias, zero-demand counts, and MAPE over non-zero actual days only. It reports insufficient data explicitly and never changes stock.

The source records are local user-entered or simulated demand rather than an external sales feed. No supplier lead time or automatic purchasing is assumed.

## Resource use

The feature extraction and forecast backtest use SQLite and Python standard-library math/date operations. No training dependency, GPU, remote endpoint, or continuously running process is required.
