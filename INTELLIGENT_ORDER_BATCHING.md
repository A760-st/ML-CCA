# Intelligent order batch preview

The existing Customer Orders page offers a read-only preview over actual pending orders. It groups orders with matching urgency, prefers shared product cells and then nearby shelf locations, and respects a configurable maximum batch size.

For each proposed batch, the service calculates separate trips for each order and one combined tour through distinct product locations to packing, using the actual positions of currently idle available robots and the existing A*/nearest-neighbour router. Output includes order IDs, selected robot estimate, trip counts, distance and simulated handling-time estimates.

The estimate assumes one trip per order in the separate case and one batch trip in the grouped case. It is not an executed batch: no robot is assigned, no inventory is additionally reserved or deducted, no order status changes, and no fulfillment result is claimed. The existing transactional fulfilment engine remains responsible for stock validation and exactly-once deductions.
