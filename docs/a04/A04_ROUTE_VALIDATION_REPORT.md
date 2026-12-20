# A04 — Independent Route Validation Report

**Status: PASS**  
**Validation workflow:** [Run #3](https://github.com/kimxuyen03/ambulance--route-optimization/actions/runs/50633545935)  
**Evidence artifact:** [a04-independent-route-validation.zip](https://github.com/kimxuyen03/ambulance--route-optimization/actions/runs/50633545935/artifacts/17369121393)  
**Validated at:** 2026-12-20 13:50:43 UTC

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

**Cache limitation:** D05 records prediction-cache hits but does not include a matched cache-disabled run. The counters therefore describe cache activity; they do not prove a causal reduction in runtime. The sampled peak RSS is process-level memory and is not a cache-only memory measurement. A separate reverse-Dijkstra cold/warm cache reference is not included in this PASS result.

## 6. Prediction quality and research limitations

D05's prediction-metrics artifact reports, on 87 reachable origin/scenario samples:
- ML heuristic MAE: 46.28 seconds.
- ML heuristic RMSE: 60.46 seconds.
- Overestimation rate: 80.46%.
- Maximum overestimation: 127.67 seconds.

The learned heuristic is approximate. The D04 model contract does not guarantee admissibility, route optimality or a formal suboptimality bound. The D05 Gate record also discloses that the same hospital holdout had been exposed in earlier A03 evaluations. It is therefore not a pristine unseen test set. Traffic is simulated, so the measured ETA is not observed real-world ambulance travel time.

## 7. Handoff

- **D06:** may use the validated D05 raw outputs and this report for summary/plots; preserve per-algorithm denominators and the 45 no-route outcomes.
- **L05:** must disclose the holdout exposure, simulated traffic, A*-ML approximation and inference overhead; do not claim A*-ML is faster or optimal.
- **D08:** review this report, the workflow artifact and the source SHA identities.
- **D05 cache work:** if a reverse-Dijkstra cache comparison is later added, report cold build + queries, warm lookup + full route reconstruction, reuse key, event invalidation and memory separately. Do not compare lookup-only against full search.

## 8. Reproduction

From the repository root on branch `feature/A04-route-validation`:

```bash
python -B -m unittest discover -s tests -p "test_a04_route_validation.py" -v
python -B scripts/a04_validate_routes.py \
  --graph data/hanoi-road-snapshot-candidate-v1/hanoi-road-graph.json \
  --d03-dir "$D03_DIR" \
  --d05-dir /tmp/a04-inputs/docs/d05 \
  --output-dir results/a04
```

The CI workflow downloads the frozen D03 package, fetches D05 evidence from `feature/D05-main-benchmark`, recomputes the seven output hashes, runs the independent checks, and uploads the machine-readable JSON plus this report.
