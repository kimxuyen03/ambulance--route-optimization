---
tags:
- sklearn
- regression
- ambulance-routing
- learned-heuristic
- graph-search
- research
pipeline_tag: tabular-regression
datasets:
- NgocMinh1107/hanoi-ambulance-routing-dataset
---

# Hanoi Ambulance Routing - Learned A* Heuristic

## 1. Model Overview

This model is a supervised regression model developed
by Group 9 for ambulance routing research in Hanoi.

It estimates the remaining travel time from a road
network node to a destination under a simulated
traffic scenario.

The prediction is used as a learned heuristic in A*.

The model does not directly generate a complete route.

## 2. Model Details

| Property | Value |
|---|---|
| Model type | HistGradientBoostingRegressor |
| Framework | scikit-learn |
| Task | Supervised regression |
| Input features | 13 |
| Target | Optimal remaining travel time |
| Target unit | Seconds |
| Serialization | joblib |
| Training device | CPU |
| Training samples | 29,250 |
| Validation samples | 7,500 |

The model file is `model.joblib`.

Model SHA256:

`ce8e59b8e19fe5ec309006a05da8778ebc975073a8c896c031244084c60b5db2`

Feature extractor SHA256:

`ee40c124355650ccfaa0b85d446046c4e078318f29f15226c4a7af252866cdde`

## 3. Training Data

Training labels are generated using Reverse Dijkstra
on a frozen Hanoi road graph.

The training set uses 20 surrogate destination goals,
while validation uses five other surrogate goals.

Three hospital destinations are retained for testing.

Training and validation datasets contain 29,250 and
7,500 sampled feature rows, respectively.

The held-out hospital test data were not used for fitting
or hyperparameter tuning.

Companion dataset: https://huggingface.co/datasets/NgocMinh1107/hanoi-ambulance-routing-dataset

## 4. Input Features

The model expects the following exact feature order:

1. h_geo_s
2. haversine_km
3. abs_delta_lat_deg
4. abs_delta_lng_deg
5. open_out_degree
6. open_in_degree
7. mean_out_cost_s
8. slow_edge_count
9. closed_edge_count
10. is_normal
11. is_congestion
12. is_closure
13. nearest_affected_endpoint_km

The complete runtime contract is provided in
`model_schema.json` and `feature_manifest.json`.

## 5. Training Configuration

| Hyperparameter | Value |
|---|---:|
| Loss | squared_error |
| Learning rate | 0.1 |
| Maximum iterations | 100 |
| Maximum leaf nodes | 15 |
| Minimum samples per leaf | 20 |
| Maximum bins | 255 |
| Random state | 20261217 |
| Early stopping | False |

The model was trained on CPU using the protocol-aligned
training data.

Validation data were not used for fitting.

Prediction reproducibility was verified in the original
training environment.

## 6. Integration into A*

The conventional geographical heuristic is replaced
by the predicted remaining travel time.

The search priority becomes:

`f(n) = g(n) + h_ML(n)`

Here:

- `g(n)` is the accumulated travel-time cost.
- `h_ML(n)` is the predicted remaining travel time.

The runtime integration includes:

- A zero heuristic at the goal.
- Geographical fallback for non-finite predictions.
- Clamping of negative predictions.
- Reopening nodes when a better accumulated cost is found.

The learned heuristic is not guaranteed to be admissible
or consistent.

These safeguards do not guarantee optimal routes.

## 7. Experimental Evaluation

The main experiment contains:

- 30 origin-destination pairs.
- Three traffic scenarios.
- Five routing configurations.
- Three repeated executions.

Total: 1,350 runs.

A*-ML accounts for 270 runs, of which 261 have
reachable destinations and nine have no feasible route.

All 1,350 runs passed the recorded correctness checks.

Route validity does not imply route optimality.

### Prediction accuracy

Prediction metrics are calculated at the origin of
87 unique reachable OD-scenario combinations.

| Metric | Geographical heuristic | ML heuristic |
|---|---:|---:|
| MAE (seconds) | 109.6565 | 46.2750 |
| RMSE (seconds) | 132.9233 | 60.4644 |
| Overestimation rate | 0% | 80.4598% |

### Routing performance

| Metric | A* | A*-ML |
|---|---:|---:|
| Median query time (ms) | 140.69 | 2227.70 |
| P95 query time (ms) | 249.65 | 7643.36 |
| Mean node expansions | 4396.52 | 2887.99 |
| Mean ETA gap (%) | 0.0000 | 4.9634 |
| Optimal routes | 261/261 | 57/261 |

Query-time and expansion statistics use 270 runs
per configuration, including no-route cases.

ETA gap and optimal-route statistics use the
261 reachable runs per configuration.

## 8. Interpretation of Results

Compared with the geographical heuristic, the learned
heuristic reduces MAE by approximately 57.8%.

Compared with conventional A*, A*-ML reduces mean node
expansions by approximately 34.3%.

However, median query time is approximately 15.8 times
higher.

Model inference accounts for approximately 91.98% of
the aggregate A*-ML query time.

The learned heuristic overestimates the optimal
remaining time in 70 out of 87 reachable prediction
samples.

The resulting routes have a mean ETA gap of
approximately 4.96% relative to Dijkstra.

The experiments therefore demonstrate a trade-off:
improved prediction accuracy and fewer expansions,
but slower queries and reduced route optimality.

The model has not demonstrated an overall routing
performance advantage.

## 9. Model Loading

The original environment uses:

- Python 3.13.14
- scikit-learn 1.10.0
- NumPy 2.5.5
- pandas 3.1.2
- joblib 1.6.0

Use the verified runtime dependencies and the original
feature extractor for reproducible inference.

The following example loads a trusted local copy:

```python
import joblib

model = joblib.load("model.joblib")

print(model.n_features_in_)
```

Only load trusted joblib files whose provenance and
checksum have been verified.

Joblib serialization may execute code during loading.

The model is not a standalone routing system.
Full routing requires the road graph, traffic-event
context, feature extractor, and the A* integration.

Refer to the project repository for routing code:

https://github.com/kimxuyen03/ambulance--route-optimization

The recorded A03 benchmark release commit is:

`ccd23734237a325377b392d6faaa83b24751c070`

## 10. Intended Use and Limitations

This model is an academic research prototype.

It is intended for:

- Comparing learned and classical heuristics.
- Investigating prediction accuracy and inference overhead.
- Studying routing efficiency and route quality.
- Reproducing the reported benchmark.

It is not intended for operational ambulance dispatch.

Limitations:

- No guaranteed admissibility or optimality.
- High inference overhead.
- Frequent overestimation.
- Evaluation on one road graph.
- Simulated rather than live traffic.
- Limited hospital destinations.

Future work may explore faster inference,
feature reduction, alternative learning models,
caching, and admissible learned heuristics.

## 11. Model and Code Licensing

The training data are derived in part from
OpenStreetMap, with the underlying road database
subject to ODbL 1.0.

Copyright OpenStreetMap contributors.

The license for redistribution of model weights
and project code must be confirmed by the project
team before public release.

## 12. Citation

Please acknowledge Group 9 when referencing this model
and the associated experimental results.

A formal paper citation may be added after publication.
