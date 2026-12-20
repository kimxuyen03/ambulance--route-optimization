# A03 – Classical Algorithm Benchmark Report

> Scope: this report documents the classical-algorithm benchmark only. It does not claim that the full A03/ML workstream is complete.

## 1. Objective

Compare Dijkstra, A*, and Weighted A* for ambulance route planning under normal traffic, congestion, and road-closure scenarios. The comparison uses the same graph, origin-destination pair, scenario event, and cost objective for all algorithms.

## 2. Experimental setup

- Road graph: `data/hanoi-road-snapshot-candidate-v1/hanoi-road-graph.json`.
- Graph status: **candidate** (not formally approved).
- D03 inputs: `cases.json`, `scenarios.json`, `event_manifest.json`, and `test_freeze_manifest.json`.
- Scenarios: 90 total — 30 normal, 30 congestion, and 30 closure.
- Algorithms: Dijkstra, A*, and Weighted A*.
- Weighted A* weight: 1.5.
- Repeats: 4 per scenario and algorithm.
- Total: 90 × 3 × 4 = **1,080 runs**.
- Candidate snapshot was explicitly enabled for this internal benchmark using `--allow-candidate-snapshot`.

Unreachable closure cases were retained as `no_route`; they were not treated as algorithm crashes or silently removed.

## 3. Execution outcomes

| Algorithm | OK | no_route | Total |
|---|---:|---:|---:|
| Dijkstra | 348 | 12 | 360 |
| A* | 348 | 12 | 360 |
| Weighted A* | 348 | 12 | 360 |
| **Total** | **1,044** | **36** | **1,080** |

The 12 `no_route` rows per algorithm represent 3 unreachable scenarios repeated 4 times each.

## 4. Overall performance

The following overall averages were calculated from successful runs:

| Metric | Dijkstra | A* | Weighted A* |
|---|---:|---:|---:|
| Average runtime (ms) | 41.7775 | 16.9621 | 4.5250 |
| Average expansions | 17,360.02 | 4,547.13 | 1,434.29 |
| Average ETA (s) | 416.52 | 416.52 | 424.30 |
| Average gap (%) | 0 | 0 | 2.0323 |
| Median runtime (ms) | 38.1370 | 14.5514 | 2.5337 |
| P95 runtime (ms) | 77.4396 | 40.2256 | 13.0392 |

A* reduced average search runtime by approximately 59.4% and average node expansions by approximately 73.8% relative to Dijkstra. Its observed gap was zero on successful runs.

Weighted A* reduced average search runtime by approximately 89.2% and node expansions by approximately 91.7% relative to Dijkstra. This speed improvement came with an average gap of 2.0323% and a maximum observed gap of 15.4851%.

**Timing scope:** `runtime_ms` measures the search call. The one-time/shared heuristic preprocessing field `shared_heuristic_prep_ms` is reported separately and is not included in the runtime averages above.

## 5. Results by scenario

| Algorithm | Scenario | Samples | Avg runtime (ms) | Median (ms) | P95 (ms) | Avg expansions | Avg gap (%) | Max gap (%) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| A* | Closure | 108 | 17.5458 | 15.0423 | 38.7031 | 4,629.59 | 0 | 0 |
| Dijkstra | Closure | 108 | 43.0164 | 35.4920 | 87.9687 | 17,715.78 | 0 | 0 |
| Weighted A* | Closure | 108 | 4.5644 | 2.4788 | 10.9699 | 1,450.85 | 1.7730 | 9.5361 |
| A* | Congestion | 120 | 16.2818 | 13.9530 | 40.0315 | 4,612.73 | 0 | 0 |
| Dijkstra | Congestion | 120 | 40.7589 | 36.7891 | 76.0363 | 17,275.93 | 0 | 0 |
| Weighted A* | Congestion | 120 | 4.5508 | 2.5239 | 12.3206 | 1,450.40 | 2.0736 | 14.3386 |
| A* | Normal | 120 | 17.1171 | 14.4164 | 45.4349 | 4,407.30 | 0 | 0 |
| Dijkstra | Normal | 120 | 41.6811 | 38.7078 | 74.3215 | 17,123.93 | 0 | 0 |
| Weighted A* | Normal | 120 | 4.4638 | 2.5337 | 17.9663 | 1,403.27 | 2.2245 | 15.4851 |

## 6. Weighted A* quality analysis

Among 348 successful Weighted A* runs:
- Average gap: 2.0323%.
- Maximum gap: 15.4851%.
- 40 runs (11.49%) had a gap greater than 5%.

The highest observed gaps included H01-mid-01 under normal traffic (15.4851%) and congestion (14.3386%). Repeated runs of the same frozen scenario returned the same route cost, so these gaps reflect route-selection trade-offs rather than ordinary runtime fluctuation.

## 7. Conclusion

- **Dijkstra** is the optimal-cost reference but requires the most search work.
- **A*** provides the best observed balance: materially faster than Dijkstra while matching its route cost on successful test runs.
- **Weighted A*** is the fastest and expands the fewest nodes, but may return a higher-cost route.

For this benchmark, A* is recommended as the primary classical baseline where route quality is important. Weighted A* should remain a speed-oriented comparison option rather than being presented as cost-optimal.

## 8. Limitations and reproducibility

1. The road graph is marked `candidate`, not `approved`. These results are internal pilot/review results, not official results on an approved graph.
2. D03 scenarios are frozen test scenarios, not live traffic observations or a live traffic time series.
3. Runtime figures cover the search call and exclude shared heuristic preprocessing.
4. Results describe this graph and frozen test set; they should not be generalized to all Hanoi traffic conditions.

The raw run-level output is generated locally as `results/a03_classical_raw.csv`. The grouped summary is stored as `results/a03_classical_summary.csv`.
