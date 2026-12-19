# A03 – Frozen Runner and A*-ML Integration

## 1. Scope

This report records the implementation and reproducible benchmark design for
A03. The benchmark uses the frozen D03 dataset, the candidate D02 Hanoi graph,
and the D04 trained model. It is an integration/engineering validation report;
it does not claim official Hanoi routing performance while the road snapshot
remains marked candidate.

## 2. Agreed benchmark configuration

The runner is configured to produce exactly 1,350 rows:

| Algorithm group | Scenarios | Repeats | Rows |
|---|---:|---:|---:|
| Dijkstra | 90 | 4 | 360 |
| A* | 90 | 4 | 360 |
| Weighted A* | 90 | 4 | 360 |
| A*-ML | 90 | 3 | 270 |
| **Total** | | | **1,350** |

The three A*-ML repeats use repeat indices 1–3, which pair with the first
three Dijkstra repeats as the route-cost oracle. The runner rejects a different
repeat configuration and asserts the total row count before writing a
successful summary. The 90 frozen scenarios comprise 30 normal, 30 congestion,
and 30 closure cases. Unreachable results remain in the raw CSV as no_route.

## 3. Timing and diagnostic fields

For each A*-ML query, the runner records:

- runtime_ms: total query runtime, including query preparation and search.
- ml_query_prepare_ms: query-level model/cost/heuristic setup.
- heuristic_prepare_ms: A02 search's heuristic preparation field.
- feature_extraction_ms and feature_extraction_avg_ms: cumulative and
  per-call time spent in the D04 feature extractor vector() method.
- ml_inference_ms and ml_inference_avg_ms: cumulative and per-prediction
  time spent inside model.predict() only.
- Prediction, fallback, negative-clamp and goal-shortcut counters.
- Search expansions, unique expansions, reopens, stale heap pops, route data,
  and empirical gap against the matching Dijkstra run.

Timing uses time.perf_counter_ns(). The model is evaluated one feature row at
a time, so the benchmark restricts numerical-library thread pools to one
thread during A*-ML runs to avoid unnecessary thread-pool overhead.

## 4. Regression tests

The workflow runs the following focused tests before the real D04 pilot and the
full benchmark:

1. test_a02_ml_search.py – goal heuristic, finite/non-finite fallback,
   negative clamp, reopen behaviour, stale heap entries and no-route handling.
2. test_a03_runner.py – common classical inputs, oracle comparison and
   unreachable-route retention.
3. test_a03_ml_timing.py – separate feature/inference counters, goal shortcut,
   and one model prediction for a non-goal query.
4. test_a02_ml_integration.py – real D04 feature/prediction parity pilot using
   the externally supplied frozen pilot inputs.

## 5. Final benchmark result – Run #15

The final run is GitHub Actions
[Run #15 (50503346201)](https://github.com/kimxuyen03/ambulance--route-optimization/actions/runs/50503346201)
on commit `7c7a2b9eaeedd77edf3f400c3706a34988adaad8`. The workflow concluded
**success**. All steps completed, including the three routing/timing regression
suites, the real D04 integration pilot, the full benchmark, and both artifact
uploads.

### Run counts

| Algorithm | OK | no_route | Errors | Total |
|---|---:|---:|---:|---:|
| Dijkstra | 348 | 12 | 0 | 360 |
| A* | 348 | 12 | 0 | 360 |
| Weighted A* | 348 | 12 | 0 | 360 |
| A*-ML | 261 | 9 | 0 | 270 |
| **Total** | **1,305** | **45** | **0** | **1,350** |

The unreachable cases are three closure scenarios. They are retained as
`no_route` and are not treated as runtime failures. The summary explicitly
confirms `total_actual_rows = 1350` and `total_rows_target_met = true`.

### Classical algorithm results

| Metric | Dijkstra | A* | Weighted A* |
|---|---:|---:|---:|
| Mean runtime (ms) | 60.33 | 172.53 | 154.35 |
| P95 runtime (ms) | 134.60 | 211.25 | 170.50 |
| Mean expansions | 16,782.32 | 4,396.52 | 1,387.46 |
| Mean empirical gap (%) | 0.00 | 0.00 | 2.03 |
| Maximum gap (%) | 0.00 | 0.00 | 15.49 |

Runtime values include each algorithm's heuristic preparation as represented by
the runner. They should not be interpreted as pure priority-queue/search time.
A* matched Dijkstra's path cost on all 348 reachable runs in this dataset.
Weighted A* expanded fewer nodes, with an observed route-cost trade-off.

### A*-ML results and new timing fields

| Metric | Result |
|---|---:|
| A*-ML rows | 270 |
| Successful / no_route / errors | 261 / 9 / 0 |
| Mean total runtime per query | 3,383.71 ms |
| Median total runtime | 2,416.78 ms |
| P95 total runtime | 11,859.20 ms |
| Mean node expansions | 3,805.73 |
| Mean empirical gap vs Dijkstra | 4.48% |
| Median / P95 / maximum gap | 2.79% / 12.72% / 34.59% |
| Total model predictions | 1,137,291 |
| Mean cumulative inference time per query | 3,100.99 ms |
| Mean inference time per `model.predict()` | 0.737 ms |
| Mean cumulative feature extraction per query | 46.84 ms |
| Mean feature extraction time per call | 0.0112 ms |
| Non-finite fallbacks | 0 |
| Negative clamps | 0 |

The `ml_inference_ms` measure accumulates all model calls during one route
search; `ml_inference_avg_ms` reports the average for one model call.
Likewise, `feature_extraction_ms` is the cumulative time for one route query,
and `feature_extraction_avg_ms` is per feature-extraction call. The inference
count and timing explain most of the A*-ML route runtime: a single prediction is
sub-millisecond, but thousands of predictions are made per route on this graph.

D04 does not guarantee heuristic admissibility or A*-ML optimality. The
4.48% mean and 34.59% maximum gaps are empirical measurements on this candidate
snapshot, not a formal suboptimality guarantee.

### Regression and integration evidence

The workflow ran the focused A02/A03 routing tests and the timing test
successfully. The real D04 pilot checked nine frozen validation scenarios,
675 sampled feature rows, and goal-node behaviour. It reported:
- Feature parity: PASS; maximum feature difference
  `3.410605131648481e-13`.
- Prediction parity: PASS; maximum prediction difference `0.0` seconds.
- `h_ML(goal) = 0`: PASS.

### Final artifacts

- [A03 final benchmark evidence – raw CSVs and summary JSON](https://github.com/kimxuyen03/ambulance--route-optimization/actions/runs/50503346201/artifacts/17316662366)
- [D03/D04 package inventory](https://github.com/kimxuyen03/ambulance--route-optimization/actions/runs/50503346201/artifacts/17315954146)
- [Run #15 and complete workflow logs](https://github.com/kimxuyen03/ambulance--route-optimization/actions/runs/50503346201)

The earlier Run #8 (1,440 rows) is historical only. Run #15 is the final
evidence for the agreed 1,350-row configuration.

## 7. Constraints and limitations

- The D02 graph is still marked candidate; all benchmark results remain
  internal review evidence until the project approves a frozen graph.
- D03 scenarios are frozen simulations, not live traffic observations.
- D04's schema states that its learned heuristic is not guaranteed admissible,
  A*-ML is not guaranteed optimal, and no formal suboptimality bound is claimed.
  Report empirical path-cost gaps against Dijkstra.
- Runtime values depend on the hosted CI runner and should be compared using
  the same workflow environment and timing scope.
