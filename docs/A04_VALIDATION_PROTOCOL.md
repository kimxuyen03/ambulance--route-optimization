# A04 — Route validation protocol

## Purpose
Independently validate D05 main routes before D06 aggregates performance. A04 checks route content and recomputes its metrics; it does not rely only on the correctness flag written by D05.

## Frozen inputs
- D03 frozen OD cases, scenarios, event manifest and test-freeze manifest.
- Frozen candidate graph snapshot `hanoi-road-snapshot-candidate-v1` and its SHA-256 (`7a160ba119536bc9095976a6ed552ffb5618f334f2ea13b207da593267bda1b0`). This snapshot is explicitly a candidate, not an approved production graph.
- D05 main raw CSV, route JSONL, execution schedule, execution manifest, summary, environment, prediction metrics, Gate record and delivery manifest.
- D04 protocol model identity is checked by SHA-256. A04 does not retrain or replace the model.

## Validation procedure
1. Recompute D05 output checksums from execution_manifest.json.
2. Confirm all raw rows, route records and schedule jobs have unique matching run IDs and matching OD/scenario/configuration/repeat identities.
3. Reconstruct every route against frozen D03 inputs; verify start/end nodes, directed edge IDs, direction, closure rules and node/edge count.
4. Independently recompute route distance and ETA using the frozen cost model: 40 km/h normal, 12 km/h on slowed directed edges, and closed directed edges unavailable.
5. Independently run Dijkstra on the frozen directed graph for every OD/scenario pair. Compare this oracle to D05 Dijkstra and every configuration's oracle, gap and optimal-match flags.
6. Retain no-route cases and all failures. Any mismatch makes A04 FAIL; no rows are silently dropped.
7. Summarize query/search timing, expansions, ML inference, feature extraction, cache counters and sampled process memory with explicit units.
8. Run the separate reverse-Dijkstra cold/warm reference against the same frozen Dijkstra workload. Reuse a reverse tree only when the destination and directed slow/closed-edge signatures match exactly. Warm timing must include full route reconstruction; cold amortized timing must include static-index build, event-tree builds and warm queries. Keep this reference separate from D05's algorithm timing matrix.

## Interpretation guardrails
- A*-ML is approximate. D04 does not guarantee heuristic admissibility, optimality or a formal suboptimality bound.
- D05 has cache-on counters but no matched cache-disabled control. These counters do not establish causal wall-clock savings or a cache-only memory footprint.
- The approved Gate record discloses historical exposure of the same hospital holdout in earlier A03 runs. It is not a pristine unseen test set.
- The graph is a frozen candidate snapshot; PASS means the tested routes are internally consistent against that snapshot, not that the road data is production-approved.
- Traffic conditions are simulated, not observed ambulance traffic.

## Reproduction
The workflow `.github/workflows/a04-independent-validation.yml` downloads the frozen D03 inputs and retrieves the immutable D05 evidence from `feature/D05-main-benchmark`, then runs the A04 regression suite and validator.

Outputs:
- `results/a04/a04_validation_report.json`
- `results/a04/A04_ROUTE_VALIDATION_REPORT.md`
- `results/a04/a04_reverse_cache_reference.json`
- `results/a04/A04_REVERSE_CACHE_REFERENCE.md`
