---
tags:
- ambulance-routing
- road-network
- openstreetmap
- machine-learning
- graph-search
- tabular-regression
task_categories:
- tabular-regression
configs:
- config_name: default
  data_files:
  - split: train
    path: protocol_train_features.csv.gz
  - split: validation
    path: protocol_val_features.csv.gz
---

# Hanoi Ambulance Routing Research Dataset

## 1. Dataset Overview

This dataset supports a controlled experimental study of
ambulance routing in Hanoi, Vietnam, conducted by Group 9.

The project investigates classical routing algorithms and
machine-learning-based heuristics under simulated traffic
conditions.

The dataset contains a fixed road graph, hospital locations,
origin-destination pairs, traffic events, machine learning
splits, Reverse Dijkstra labels, and protocol-aligned features.

Companion model: https://huggingface.co/NgocMinh1107/hanoi-ambulance-routing-ml

## 2. Road Graph

The road network is derived from OpenStreetMap data
and a legacy ambulance routing project.

| Property | Value |
|---|---:|
| Nodes | 37,941 |
| Road records | 40,901 |
| Directed edges | 74,866 |
| One-way road records | 6,936 |
| Two-way road records | 33,965 |

Graph SHA256:

`7a160ba119536bc9095976a6ed552ffb5618f334f2ea13b207da593267bda1b0`

The original snapshot identifier is
`hanoi-road-snapshot-candidate-v1`.

The graph content was subsequently approved for the
experimental benchmark without changing its bytes.

The original metadata and approved metadata are retained
for provenance.

## 3. Hospital Destinations

Three hospital destinations are used for held-out testing:

- H01: Bach Mai Hospital.
- H02: Vietnam-Germany Hospital.
- H03: Saint Paul General Hospital.

Representative hospital access points are mapped to
existing nodes in the frozen road graph.

## 4. Origin-Destination Pairs and Traffic Scenarios

The benchmark contains 30 origin-destination pairs,
with 10 pairs for each hospital.

Each pair has three simulated traffic scenarios:

| Scenario | Description |
|---|---|
| Normal | Travel speed of 40 km/h |
| Congestion | Selected directed edges slowed to 12 km/h |
| Closure | Selected directed edges excluded from routing |

The complete test set contains 90 OD-scenario combinations.

Of these, 87 have a reachable destination and three
closure scenarios have no feasible route.

Unreachable cases are retained in the routing benchmark.

The dataset does not represent live traffic conditions.

## 5. Machine Learning Splits

Training, validation, and testing are separated by
destination goals and non-normal traffic event signatures.

| Split | Destination goals | Feature rows |
|---|---:|---:|
| Training | 20 surrogate goals | 29,250 |
| Validation | 5 surrogate goals | 7,500 |
| Testing | 3 hospitals | Not pre-generated |

Random seeds:

- Training: 20261217.
- Validation: 20261218.
- Testing: 20261215.

All splits share the same frozen road graph.

The held-out hospital destinations were not used
for model fitting or hyperparameter tuning.

Historical engineering tests used the same benchmark
inputs before protocol alignment. The project team
reported that those results were not used for tuning.

The held-out set should therefore not be interpreted
as a completely unseen external city or blind dataset.

## 6. Label Generation

Optimal cost-to-go labels are generated with Reverse Dijkstra.

For a fixed goal and traffic event, directed edges are
reversed while preserving their travel-time costs.

Dijkstra is then executed from the destination to obtain
optimal remaining travel times for reachable nodes.

The target column is `label_eta_s`, measured in seconds.

Unreachable nodes are excluded from the sampled regression
feature tables, but remain represented in the relevant
raw labels and routing benchmark.

The raw label files contain:

- Training labels: 2,276,460 rows.
- Validation labels: 569,115 rows.

The protocol uses stratified sampling of reachable nodes.

## 7. Feature Schema

The final protocol contains 13 input features,
in the following exact order:

| No. | Feature |
|---:|---|
| 1 | h_geo_s |
| 2 | haversine_km |
| 3 | abs_delta_lat_deg |
| 4 | abs_delta_lng_deg |
| 5 | open_out_degree |
| 6 | open_in_degree |
| 7 | mean_out_cost_s |
| 8 | slow_edge_count |
| 9 | closed_edge_count |
| 10 | is_normal |
| 11 | is_congestion |
| 12 | is_closure |
| 13 | nearest_affected_endpoint_km |

These features describe geographical information,
graph connectivity, and simulated traffic conditions.

The exact definitions and feature order are recorded in
`protocol_feature_manifest.json`.

## 8. Repository Contents

| File or group | Description |
|---|---|
| hanoi-road-graph.json | Frozen road network |
| metadata.json | Original graph metadata |
| metadata.approved.json | Approved snapshot metadata |
| hospital_manifest.json | Hospital-to-node mappings |
| hospital_sources.json | Hospital location sources |
| cases.json | Frozen test OD pairs |
| scenarios.json | Frozen test traffic scenarios |
| ml_split_manifest.json | ML split definitions |
| ml_scenarios.json | ML traffic scenarios |
| train_labels.csv.gz | Raw training labels |
| val_labels.csv.gz | Raw validation labels |
| sampled_train_labels.csv.gz | Sampled training labels |
| sampled_val_labels.csv.gz | Sampled validation labels |
| protocol_train_features.csv.gz | Final training features |
| protocol_val_features.csv.gz | Final validation features |
| Other manifests | Checksums, validation and provenance |

The Dataset Viewer configuration exposes only the two
protocol feature tables as train and validation splits.

Graph files, raw labels, and held-out test artifacts
are available separately in the repository.

No pre-generated test feature table is included.

## 9. Loading the Feature Tables

Using Python and pandas after downloading the dataset:

```python
import pandas as pd

train = pd.read_csv("protocol_train_features.csv.gz")
validation = pd.read_csv("protocol_val_features.csv.gz")

print(train.shape)
print(validation.shape)
```

Consult the feature manifest before constructing model inputs.
Metadata and target columns must not be treated as features.

The original experiment configuration references the
original local graph location. Adjust file paths when
reproducing the experiment in a different directory.

## 10. Source and Attribution

Road data:

Copyright OpenStreetMap contributors.

https://www.openstreetmap.org/copyright

The OpenStreetMap-derived road database is subject to
the Open Database License (ODbL) 1.0.

https://opendatacommons.org/licenses/odbl/1-0/

The original legacy project is available at:

https://github.com/Anatralmao/ambulance

The Group 9 project repository is:

https://github.com/kimxuyen03/ambulance--route-optimization

Licensing and redistribution terms for additional
project-generated artifacts must be confirmed by the
project team before public release.

## 11. Limitations and Intended Use

This dataset is intended for academic research,
reproducible experiments, and educational purposes.

Important limitations include:

- Traffic conditions are simulated rather than live.
- Only three hospital destinations are evaluated.
- Experiments use a single frozen urban road network.
- Labels are optimal under the specified simulated cost model,
  not observed ambulance travel times.
- Generalization to other cities and actual emergency
  operations has not been established.

This dataset must not be treated as a validated
real-world emergency dispatch system.

## 12. Citation

Please acknowledge Group 9, the original ambulance
routing project, and OpenStreetMap contributors when
referencing this dataset.

A formal paper citation may be added after publication.
