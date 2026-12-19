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

## 5. Previous run and reason for rerun

GitHub Actions run
[50498518060](https://github.com/kimxuyen03/ambulance--route-optimization/actions/runs/50498518060)
completed successfully on 19 December 2026. That earlier run produced
1,080 classical rows and 360 A*-ML rows (1,440 total), with zero A*-ML error
rows. It did not yet separate cumulative feature-extraction and model-inference
times. It is retained as historical integration evidence only; it must not be
used as the final 1,350-row benchmark.

## 6. Updated workflow evidence

The updated workflow will upload:
- a03_classical_d03_90scenarios_raw.csv
- a03_astar_ml_d03_90scenarios_raw.csv
- a03_full_benchmark_summary.json
- the D03/D04 package inventory JSON

The new run is the authoritative evidence for the 1,350-row target and the
feature/inference timing distributions. Its result, run URL, and artifact URL
are to be recorded here after GitHub Actions completes.

## 7. Constraints and limitations

- The D02 graph is still marked candidate; all benchmark results remain
  internal review evidence until the project approves a frozen graph.
- D03 scenarios are frozen simulations, not live traffic observations.
- D04's schema states that its learned heuristic is not guaranteed admissible,
  A*-ML is not guaranteed optimal, and no formal suboptimality bound is claimed.
  Report empirical path-cost gaps against Dijkstra.
- Runtime values depend on the hosted CI runner and should be compared using
  the same workflow environment and timing scope.
