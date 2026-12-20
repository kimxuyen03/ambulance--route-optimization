# A04 — Independent Route Validation Report

**Status: PASS**  
**Validation workflow:** [Run #9 — SUCCESS](https://github.com/kimxuyen03/ambulance--route-optimization/actions/runs/50635924790)  
**Evidence artifact:** [a04-independent-route-validation.zip](https://github.com/kimxuyen03/ambulance--route-optimization/actions/runs/50635924790/artifacts/17370161458)  
**Validated at:** 2026-12-20 14:14:09 UTC  
**A04 test-fix commit:** [`e7e9c37`](https://github.com/kimxuyen03/ambulance--route-optimization/commit/e7e9c379a20cbd04c00b782cae82715c837e68fe)

## 1. Scope and provenance

A04 independently checked the D05 main benchmark against the frozen D03 OD/event inputs and the exact graph/model identities used by D05. It does not treat D05's `correctness=PASS` flag as sufficient evidence.

| Input | Identity |
|---|---|
| A03 release commit | `ccd23734237a325377b392d6faaa83b24751c070` |
| Graph | `hanoi-road-snapshot-candidate-v1` |
| Graph SHA-256 | `7a160ba119536bc9095976a6ed552ffb5618f334f2ea13b207da593267bda1b0` |
| D04 model SHA-256 | `ce8e59b8e19fe5ec309006a05da8778ebc975073a8c896c031244084c60b5db2` |
| D03 test-freeze SHA-256 | `761a6fcdaee2bfb3300a92736b870f97a0dbf14a6ef9a57e331deecccf895025` |
| D05 Gate record SHA-256 | `8180c09f12f0b4cad24f842a23270ccb7d07c46d7e3e185cf08370f89ef3ffc4` |

## 2. Validation coverage

| Check | Result |
|---|---:|
| D05 raw CSV records | 1,350 |
| Stored route JSONL records | 1,350 |
| Frozen schedule records | 1,350 |
| Unique OD/scenario pairs | 90 |
| OD/scenario/repeat blocks | 270 |
| Reachable records | 1,305 |
| Valid no-route records | 45 |
| Error records | 0 |
| D05 output checksums recomputed | 7/7 |
| Independent Dijkstra oracle pairs | 90/90 |
| Route records independently validated | 1,350/1,350 |
| Validation issues | 0 |

The validator checked unique and matching run IDs, schedule/configuration/repeat identity, graph/model provenance, canonical event hashes, OD endpoints, directed edge IDs, edge direction, closed-edge exclusion, path/edge count, route distance, ETA, oracle cost, reported gap and optimal-match flag. It independently ran Dijkstra on every frozen OD/scenario pair. No-route outcomes were retained and checked rather than discarded.

## 3. Route quality and optimality

Gap is calculated against the independent time-optimal Dijkstra oracle, only for reachable records.

| Configuration | Runs | Reachable | No route | Optimal matches | Mean gap | Median gap | P95 gap | Max gap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Dijkstra | 270 | 261 | 9 | 261/261 | 0.00% | 0.00% | 0.00% | 0.00% |
| A* | 270 | 261 | 9 | 261/261 | 0.00% | 0.00% | 0.00% | 0.00% |
| WA*-1.5 | 270 | 261 | 9 | 45/261 | 2.03% | 1.17% | 9.54% | 15.49% |
| WA*-2.0 | 270 | 261 | 9 | 36/261 | 6.55% | 4.97% | 20.89% | 26.26% |
| A*-ML | 270 | 261 | 9 | 57/261 | 4.96% | 2.80% | 15.98% | 18.61% |

Dijkstra and A* both matched the independently recomputed optimum on all reachable queries. Weighted A* and A*-ML produced valid routes, but are not guaranteed to be optimal; their observed gaps are empirical results for this workload, not formal bounds.

## 4. Runtime and search effort

All times are milliseconds. Query time includes the query preparation field reported by D05; search wall time is the search-only reference. Compare paired workload and denominators, not isolated averages.

| Configuration | Query median | Query P95 | Search median | Mean expansions |
|---|---:|---:|---:|---:|
| Dijkstra | 59.31 | 145.61 | 48.05 | 16,782 |
| A* | 140.69 | 249.65 | 126.99 | 4,397 |
| WA*-1.5 | 129.48 | 215.64 | 116.88 | 1,387 |
| WA*-2.0 | 126.21 | 201.43 | 113.53 | 741 |
| A*-ML | 2,227.70 | 7,643.36 | 2,211.38 | 2,888 |

A* substantially reduced expansions relative to Dijkstra but was slower in this recorded environment. A*-ML's expansion count was below A*'s, but its query time was much higher because of model prediction overhead. Fewer expansions do not by themselves mean lower runtime.

## 5. A*-ML inference, feature and cache telemetry

| Metric | Observed |
|---|---:|
| Heuristic requests | 859,392 |
| Model predictions | 609,471 |
| Feature-extraction calls | 609,471 |
| Prediction-cache hits | 249,921 |
| Cache-hit ratio (hits / heuristic requests) | 29.08% |
| Aggregate inference time | 726,112.42 ms |
| Mean inference time per prediction | 1.191 ms |
| Aggregate feature-extraction time | 12,092.21 ms |
| Mean feature-extraction time per call | 0.0198 ms |
| Non-finite fallbacks | 0 |
| Negative clamps | 0 |
| D05 sampled process peak RSS | 307.76 MiB |

**Interpretation:** D05's prediction-cache counters describe cache activity; D05 has no matched cache-disabled A*-ML run, so they do not establish a causal ML-cache speedup. The sampled peak RSS is process-level memory, not cache-only memory. A separate reverse-Dijkstra cold/warm reference is now included in Section 6; it is a reference experiment, not part of D05's timed algorithm matrix.

## 6. Reverse-Dijkstra cache reference

The separate reference experiment reuses the 270 Dijkstra jobs from the frozen D05 workload. It builds one static reverse adjacency index, then one exact reverse-Dijkstra tree for each unique destination + directed slow/closed-edge signature. Warm timing includes both tree lookup and complete route reconstruction.

| Metric | Result |
|---|---:|
| Dijkstra queries validated | 270/270 |
| Distinct OD/scenario pairs | 90 |
| Distinct (goal, event) cache keys | 63 |
| Queries reusing an existing tree | 207 |
| No-route queries retained | 9 |
| Static reverse-index build | 125.82 ms |
| Total event-tree build time | 8,524.08 ms |
| Mean event-tree build per key | 135.30 ms |
| Warm lookup + full route reconstruction, mean | 0.223 ms |
| Warm lookup + full route reconstruction, median | 0.221 ms |
| Warm lookup + full route reconstruction, P95 | 0.402 ms |
| Cold total workload | 8,710.22 ms |
| Cold amortized per query, mean | 32.26 ms |
| D05 Dijkstra search reference, mean | 56.57 ms |
| Warm queries faster than paired Dijkstra search | 270/270 |
| Cold-amortized queries faster than paired Dijkstra search | 177/270 |

### Memory (Python allocations)

| Metric | Result |
|---|---:|
| Static reverse index retained | 8.09 MiB |
| Largest event-tree incremental peak | 4.78 MiB |
| Total tracemalloc peak | 12.88 MiB |
| Largest event tree | 36,867 nodes / 36,866 next edges |

**How to read this:** warm lookup + reconstruction is very fast after the correct tree exists. Cold amortized time includes the static index and event-tree construction spread across the reused queries; it was faster than the D05 Dijkstra search reference in 174 of 270 comparisons, not all of them. This is a workload-specific reference, not proof of production speedup. It uses only three repeats per OD/scenario, and timings depend on the CI environment.

Memory figures are Python tracemalloc allocations for the reverse index/event trees. They exclude the already-loaded graph/D03 objects and native allocations; they are not whole-process RSS or an isolated cache-only memory budget. Cache reuse is valid only when both destination and directed slow/closed event sets match exactly.

## 7. Prediction quality and research limitations

D05's prediction-metrics artifact reports, on 87 reachable origin/scenario samples:
- ML heuristic MAE: 46.28 seconds.
- ML heuristic RMSE: 60.46 seconds.
- Overestimation rate: 80.46%.
- Maximum overestimation: 127.67 seconds.

The learned heuristic is approximate. The D04 model contract does not guarantee admissibility, route optimality or a formal suboptimality bound. The D05 Gate record also discloses that the same hospital holdout had been exposed in earlier A03 evaluations. It is therefore not a pristine unseen test set. Traffic is simulated, so the measured ETA is not observed real-world ambulance travel time.

## 8. Handoff

- **D06:** may use the validated D05 raw outputs and this report for summary/plots; preserve per-algorithm denominators and the 45 no-route outcomes.
- **L05:** must disclose the holdout exposure, simulated traffic, A*-ML approximation and inference overhead; do not claim A*-ML is faster or optimal.
- **D08:** review this report, the workflow artifact and the source SHA identities.
- **Cache reference:** use the cold/warm and memory tables above as an independent reference only; do not fold them into D05's algorithm timing matrix or present them as a controlled production cache-on/off speedup.

## 9. Reproduction

From the repository root on branch `feature/A04-route-validation`:

```bash
python -B -m unittest discover -s tests -p "test_a04_route_validation.py" -v
python -B scripts/a04_validate_routes.py \
  --graph data/hanoi-road-snapshot-candidate-v1/hanoi-road-graph.json \
  --d03-dir "$D03_DIR" \
  --d05-dir /tmp/a04-inputs/docs/d05 \
  --output-dir results/a04
python -B -m unittest discover -s tests -p "test_a04_reverse_cache_reference.py" -v
python -B scripts/a04_reverse_cache_reference.py \
  --graph data/hanoi-road-snapshot-candidate-v1/hanoi-road-graph.json \
  --d03-dir "$D03_DIR" \
  --d05-dir /tmp/a04-inputs/docs/d05 \
  --output-dir results/a04
```

The CI workflow downloads the frozen D03 package, fetches D05 evidence from `feature/D05-main-benchmark`, recomputes the seven output hashes, runs the independent checks, and uploads the machine-readable JSON plus this report.
