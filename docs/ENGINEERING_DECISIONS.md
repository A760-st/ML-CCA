# Engineering decisions and observations

This record describes current implementation choices visible in the inspected source. It does not claim access to the original development rationale.

## CPU-only object detection

- **Problem/challenge:** Offer object detection without requiring a discrete GPU, on machines with limited memory.
- **Current approach:** YOLOv8n, CPU device, 640-pixel inference, headless OpenCV, lazy model load and cache.
- **Reason observable in code:** The inference call explicitly sets `device='cpu'`; dependency files select `opencv-python-headless`.
- **Trade-off:** Inference can take seconds and dense-scene boxes/labels can overlap. Smaller models reduce resource needs but do not ensure the scene is sufficiently resolved.
- **Possible improvement:** Profile multiple representative images and use independently held-out data before changing input size/model.

## Image and checkpoint errors

- **Problem/challenge:** Invalid uploads and native-library/checkpoint failures otherwise appear as generic prediction errors.
- **Current approach:** Enforce a 10 MB limit, verify decode, distinguish OpenCV and Ultralytics imports, report missing custom checkpoints, and wrap inference errors.
- **Trade-off:** A warm cached model can hide first-load cost from later latency observations; reported latency only measures `model.predict`.
- **Possible improvement:** Add structured diagnostic logging with redaction and a documented model checksum/version.

## SQLite persistence and additive state

- **Problem/challenge:** Keep inventory, order, simulation, and activity history coherent across UI reruns and app restarts.
- **Current approach:** SQLite and explicit `transaction()` contexts. Simulation schema uses additive `CREATE TABLE IF NOT EXISTS` behavior; startup pauses an interrupted running simulation.
- **Trade-off:** SQLite is appropriate for the local single-instance prototype, but concurrent multi-instance production use is constrained.
- **Possible improvement:** Establish explicit concurrency/backup/load requirements before migrating to a managed database.

## Inventory and order consistency

- **Problem/challenge:** Open orders must not oversubscribe stock, and completed items must not be deducted repeatedly.
- **Current approach:** Reserve-count checks at order submission and stock update, and transactional fulfilment checks/deductions with per-line `deducted` state.
- **Trade-off:** Orders reserve units in local application state; there is no external ERP or inventory feed.
- **Possible improvement:** Define authoritative source-of-truth and reconciliation behavior before connecting external systems.

## Route planning

- **Problem/challenge:** Route multiple product stops around obstacles on a compact grid.
- **Current approach:** A* for individual cell-to-cell legs; deterministic nearest-neighbour stop order; compare with the caller's sequential baseline. Exact search is available in the comparison experiment only up to six stops.
- **Trade-off:** Nearest-neighbour is a heuristic and can produce a non-optimal tour. Grid distance/time is simulated.
- **Possible improvement:** Compare against bounded exact or local-search alternatives on reproducible scenarios without presenting estimates as real warehouse savings.

## Multi-robot routing versus live simulation

- **Problem/challenge:** Preview individually assigned routes without planning robots into the same cell/time or swapping through each other.
- **Current approach:** Greedy task allocation, space-time A*, cell/edge reservations, conflict report, bounded replans, and separate route table/chart. This preview does not modify orders or robot tasks. The live digital twin owns persisted occupancy and collision checks for executing simulated motion.
- **Trade-off:** Greedy assignment and finite horizon/replan limits may leave destinations unassigned or report blocked routes; the preview is not a centralized optimal scheduler.
- **Possible improvement:** Add larger scenario tests, fairness/priority measurements and replanning policies based on actual operational requirements.

## Reliability and optional integrations

- **Problem/challenge:** Optional cloud components must not prevent local use.
- **Current approach:** Local SQLite/files and simulation are defaults; adapters are selected via configuration. Docs state live AWS resources have not been verified.
- **Trade-off:** Configuration-level adapter presence is not proof of live integration or production reliability.
- **Possible improvement:** Add service-specific integration tests in an isolated cloud account only after explicit provisioning authorization.
