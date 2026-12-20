# D04 Protocol-Aligned Gate Report

## 1. Review status

- Report generated at UTC: 2026-12-20T06:06:10.004347+00:00
- Delivery: D04 protocol v1
- Standalone technical validation: PASS
- Official A03/D04 GO/NO-GO decision: PENDING TEAM REVIEW
- Pilot scope: validation surrogate goals only
- Pilot runner: A02 aligned baseline with D04 reference runtime

This report records the actual completed technical evidence.
It does not claim approval at the original 18 December gate
deadline or replace the official common-runner review.

## 2. Frozen graph and data provenance

- Graph snapshot: hanoi-road-snapshot-candidate-v1
- Graph SHA256: 7a160ba119536bc9095976a6ed552ffb5618f334f2ea13b207da593267bda1b0
- Nodes: 37941
- Road records: 40901
- Directed arcs: 74866
- Current snapshot metadata status: candidate
- D03 protocol delivery validation: PASS

The graph, hospital goals, original test OD pairs and test
events remain unchanged.

The metadata approval status must be resolved by the team
before an official benchmark requiring an approved snapshot.

## 3. Protocol-aligned model

- Model: HistGradientBoostingRegressor
- Framework: scikit-learn
- Framework version: 1.10.0
- Model SHA256: ce8e59b8e19fe5ec309006a05da8778ebc975073a8c896c031244084c60b5db2
- Training samples: 29,250
- Validation samples: 7,500
- Training surrogate goals: 20
- Validation surrogate goals: 5
- Held-out hospital goals: 3
- Features: 13
- Max iterations: 100
- Learning rate: 0.1
- Max leaf nodes: 15
- Min samples leaf: 20
- Early stopping: disabled
- Random seed: 20261217
- Target: remaining travel time in seconds
- Validation used for fitting: No
- Hospital test data used for training: No

Training uses the protocol-aligned sampled data. The original
full-label dataset and test inputs are retained without changes.

The training sample count is below 30,000 because some
goal-scenario groups have fewer than 500 eligible reachable
non-goal nodes. No oversampling is performed.

## 4. Validation prediction metrics

| Metric | ML heuristic | Geographic heuristic |
|---|---:|---:|
| MAE (seconds) | 52.4329 | 105.1679 |
| RMSE (seconds) | 73.6216 | 124.3193 |
| Overestimation rate (%) | 75.2400 | 0.0000 |
| Maximum overestimation (seconds) | 394.6181 | 0.0000 |

- Validation rows: 7,500 reachable non-goal samples
- Raw nonfinite predictions: 0
- Raw negative predictions: 0
- Batch prediction time (seconds): 0.012291

Prediction accuracy and route optimality are different
properties. ML admissibility and optimality are not guaranteed.

## 5. Runtime interface

Standalone D04 runtime checks: PASS.

The reference runtime implements:

- Ordered 13-feature input.
- Explicit scenario field.
- Zero heuristic at the goal.
- Geographic fallback for nonfinite predictions.
- Negative prediction clamping.
- Per-query prediction caching.
- Cache isolation between queries.
- Feature extraction and inference timing.

Official A03 runner integration remains to be verified.

## 6. Real-graph validation pilot

- OD pairs: 3
- Scenarios: 9
- Algorithm configurations: 5
- Repeats per configuration: 1
- Total runs: 45
- Correctness passed: 45
- Failed runs: 0

| Algorithm | Mean gap (%) | Max gap (%) | Mean expansions | Mean query (ms) | Optimal matches |
|---|---:|---:|---:|---:|---:|
| Dijkstra | 0.0000 | 0.0000 | 24807.89 | 99.93 | 9/9 |
| A* | 0.0000 | 0.0000 | 4815.00 | 163.52 | 9/9 |
| WA*-1.5 | 0.9506 | 2.6019 | 1178.33 | 135.60 | 2/9 |
| WA*-2.0 | 3.8956 | 7.0866 | 733.00 | 144.21 | 0/9 |
| A*-ML | 3.6006 | 10.4161 | 3132.78 | 2796.74 | 2/9 |

All returned routes were checked against the frozen directed
graph and scenario costs. Dijkstra and A* were checked
against exact reverse-Dijkstra oracle labels.

A*-ML expanded fewer nodes than A* in
7/9 scenarios.

A*-ML was slower than A* in
9/9 scenarios.

ML superiority is not a gate requirement.

## 7. Inference and cache diagnostics

- Actual model predictions: 20206
- Cache hits: 10889
- Cache hit rate (%): 35.0185
- Total inference time (ms): 22999.1551
- Total feature extraction time (ms): 391.9132
- Inference share of ML query time (%): 91.3729
- Feature extraction share (%): 1.5570

Cache hits are evidence of reused predictions. They are not
a controlled estimate of the wall-clock speedup from caching.

## 8. Environment and feasibility

- Python: 3.13.14
- Operating system: Windows-11-10.0.26300-SP0
- Processor: AMD64 Family 25 Model 116 Stepping 1, AuthenticAMD
- Physical CPU cores: 6
- Logical CPU threads: 12
- CPU thread limit: 6
- System RAM (GiB): 31.29
- Original pilot time (seconds): 31.843
- Sampled peak process RAM (MiB): 280.67
- Replay time (seconds): 31.902
- Replay peak RAM (MiB): 275.40

The pilot is feasible on the current CPU environment.
Full benchmark runtime is not established by this pilot.

## 9. Reproducibility

- Model reproducibility: PASS
- Model predictions compared: 7,500
- Exact prediction match: True
- Pilot reproducibility: PASS
- Pilot runs compared: 45
- Exact route match: True
- Exact expansion match: True
- Exact ML counter match: True
- Maximum ETA difference (seconds): 0.0
- Original model and pilot artifacts preserved: Yes

Timing and RAM are measurements rather than deterministic
outputs and are not required to match exactly.

## 10. Gate checklist

| Criterion | Status |
|---|---|
| Frozen graph identity | PASS |
| D03 protocol-aligned data | PASS |
| Train/validation separation | PASS |
| Model training and validation | PASS |
| Standalone runtime correctness | PASS |
| Pilot route correctness | PASS |
| Model reproducibility | PASS |
| Pilot reproducibility | PASS |
| CPU feasibility on pilot | PASS |
| Official A03 common runner compatibility | PENDING |
| Official GO/NO-GO decision | PENDING TEAM REVIEW |

## 11. Remaining integration and research-integrity issues

1. Final A03 must consume the protocol-aligned 13-feature
   schema and exact D04 model and dependency hashes.

2. A03 must pass explicit scenario information, preserve
   per-query cache isolation, and report feature and
   inference timing.

3. Official main-run coverage must follow the team protocol:
   90 OD/scenario combinations, three repeats, five
   configurations for GO (1,350 runs) or four classical
   configurations for NO-GO (1,080 runs), subject to the
   team's fallback rules.

4. Pilot evidence in this report is preliminary reference
   runner evidence. The final common runner requires
   integration verification before the official main runs.

5. Earlier project iterations exposed held-out hospital
   test cases to the research team. The current model
   alignment uses train/validation data only, but does not
   erase the earlier exposure. The team leader must review
   and document this limitation before making final test
   evaluation claims.

6. No model selection or tuning based on hospital test
   results is authorized by this report.

## 12. Conclusion

D04 protocol-aligned model training, validation, standalone
runtime tests and the preliminary real-graph pilot are
technically complete.

Recommendation: proceed to final A03 integration review.
The official GO/NO-GO decision remains with the team.

