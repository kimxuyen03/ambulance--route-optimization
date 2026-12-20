

\# D03 — L03 Protocol-Aligned Dataset



\## 1. Overview



This package is a protocol-alignment working release of the

original Ambulance D03 dataset.



It follows the sampling and feature-design requirements of:



COSE202 Group 9 — L03 Research Protocol v1.0, 17 December 2026.



Release ID: ambulance-d03-protocol-v1



Technical validation: PASS



Team review and scientific approval: PENDING



The original D03 artifacts are preserved for provenance and

reproducibility.



This release does not modify the frozen road graph, test OD

pairs, traffic scenarios, surrogate goals, or original

reverse-Dijkstra labels.



\## 2. Preserved Frozen Inputs



\- Road graph: hanoi-road-snapshot-candidate-v1

\- Nodes: 37,941

\- Road records: 40,901

\- Directed arcs before deduplication: 74,866

\- Graph SHA256:



&#x20; 7a160ba119536bc9095976a6ed552ffb5618f334f2ea13b207da593267bda1b0



\- Hospital test goals: 3

\- Test OD pairs: 30

\- Test scenarios: 90

\- Training surrogate goals: 20

\- Validation surrogate goals: 5

\- Training scenarios: 60

\- Validation scenarios: 15



Seeds:



\- Test: 20261215

\- Train: 20261217

\- Validation: 20261218



The original experiment configuration and frozen-input

checksums are unchanged.



\## 3. Motivation for Protocol Alignment



The original D03 implementation used all reachable nodes as

regression samples and a 9-feature input schema.



The L03 protocol specifies at most 500 reachable nodes per

goal/scenario, exclusion of the goal itself, approximately

balanced distance strata, and additional geographic and

scenario features.



This release implements those requirements without selecting

features or samples based on hospital test performance.



\## 4. Sampling Method



For each training or validation goal/scenario group:



1\. Reuse the verified reverse-Dijkstra labels.

2\. Exclude unreachable nodes.

3\. Exclude the goal node itself.

4\. Compute Haversine distance to the goal.

5\. Sort eligible nodes by distance, breaking ties by node ID.

6\. Divide eligible nodes into three equal-count distance strata.

7\. Sample without replacement using a deterministic group seed.

8\. Select at most 500 nodes per group.



The target allocation for a full group is:



\- Near: 167

\- Mid: 167

\- Far: 166



If fewer than 500 eligible nodes exist, all eligible nodes

are retained without oversampling.



Group seeds are deterministically derived using SHA256 from

the split seed, split name, goal ID, and scenario type.



\## 5. Sampling Results



| Split | Goal/scenario groups | Sampled rows |

|---|---:|---:|

| Training | 60 | 29,250 |

| Validation | 15 | 7,500 |

| Total | 75 | 36,750 |



The training set contains fewer than 30,000 samples because:



\- TR09 closure: 73 eligible non-goal reachable nodes.

\- TR15 closure: 177 eligible non-goal reachable nodes.



The other 58 training groups contain 500 samples each.



No event was changed to increase sample availability.



Unreachable labels remain available in the original label

artifacts for routing research and verification.



\## 6. Feature Schema



The protocol-aligned feature vector contains 13 features

in the following fixed order:



| Index | Feature | Definition |

|---:|---|---|

| 1 | h\_geo\_s | Scaled geographic ETA lower bound in seconds |

| 2 | haversine\_km | Haversine distance to goal in kilometers |

| 3 | abs\_delta\_lat\_deg | Absolute latitude displacement |

| 4 | abs\_delta\_lng\_deg | Absolute longitude displacement |

| 5 | open\_out\_degree | Number of outgoing open directed edges |

| 6 | open\_in\_degree | Number of incoming open directed edges |

| 7 | mean\_out\_cost\_s | Mean outgoing open-edge ETA cost |

| 8 | slow\_edge\_count | Number of slowed directed edges |

| 9 | closed\_edge\_count | Number of closed directed edges |

| 10 | is\_normal | Normal scenario indicator |

| 11 | is\_congestion | Congestion scenario indicator |

| 12 | is\_closure | Closure scenario indicator |

| 13 | nearest\_affected\_endpoint\_km | Minimum Haversine distance to an affected edge endpoint |



The geographic scale preserves the conservative numerical

factor used by the verified A02 implementation.



If no outgoing open edge exists, the mean outgoing cost

feature is zero.



If no affected edge exists, the nearest affected endpoint

distance is zero.



Scenario one-hot indicators use the explicit scenario type,

not an inference from the affected edge count.



Regression target:



label\_eta\_s



The target is modeled shortest-path ETA in seconds obtained

using reverse Dijkstra, not real ambulance travel-time data.



Only FEATURE\_NAMES in the protocol feature manifest may

be supplied to the model as input features.



Node IDs, goal IDs, case IDs, event signatures, labels,

sampling metadata, and exact optimal route information

must not be used as model input features.



\## 7. Main Handoff Files



The following files are the intended inputs for the

protocol-aligned D04 model:



\- protocol\_train\_features.csv.gz

\- protocol\_val\_features.csv.gz

\- protocol\_feature\_manifest.json

\- protocol\_feature\_data\_manifest.json

\- feature\_extractor\_protocol.py

\- generate\_events.py

\- ml\_protocol\_config.json



Supporting sampling artifacts:



\- sampled\_train\_labels.csv.gz

\- sampled\_val\_labels.csv.gz

\- sampling\_manifest.json

\- sampling\_validation.json



Validation evidence:



\- sampling\_validation.log

\- protocol\_features.log

\- d03\_protocol\_validation.json

\- d03\_protocol\_validation.log



Runtime integration must provide the explicit scenario name

and the original directed edge IDs to prepare\_event().



\## 8. Legacy Artifacts



The original D03 files are retained unchanged, including:



\- train\_labels.csv.gz

\- val\_labels.csv.gz

\- train\_features.csv.gz

\- val\_features.csv.gz

\- feature\_extractor.py

\- feature\_manifest.json

\- feature\_data\_manifest.json

\- README.md

\- D03\_SHA256SUMS.txt



The original 9-feature CSV files and feature manifests

must not be mistaken for the new 13-feature D04 inputs.



The original feature extractor is retained for provenance

and independent comparison of shared feature values.



The original D04 model is not compatible with the new

13-feature schema.



\## 9. Technical Validation



The following checks passed:



\- Original 34 D03 artifact checksums.

\- Frozen graph and test input checksums.

\- Goal and event separation.

\- Sampling group coverage.

\- Maximum 500 samples per goal/scenario.

\- Exclusion of unreachable nodes.

\- Exclusion of goal nodes.

\- No duplicate node sampling within a group.

\- Distance-stratified sampling.

\- Reproducible sampled node selection.

\- Exact agreement with original sampled labels.

\- Toy graph feature checks.

\- All 75 ML event contexts.

\- Agreement of shared features with the legacy extractor.

\- Validation of newly introduced features.

\- Label/feature row alignment.

\- 36,750 protocol feature rows checked.



The script prevents overwriting existing sampling outputs.

A repeated sampling invocation may therefore raise

FileExistsError. The independent sampling validation

provides the authoritative evidence for the existing

sampled artifacts.



\## 10. Reproduction



Python 3.13.14 was used in the local workflow.



The data-generation scripts use the Python standard library

and the existing D03 graph-building helper.



Use a clean working copy with the original frozen inputs

and reverse-Dijkstra label artifacts available.



Run the following scripts in order:



1\. python -B sample\_protocol\_labels.py

2\. python -B verify\_protocol\_sampling.py

3\. python -B generate\_protocol\_features.py

4\. python -B verify\_d03\_protocol\_delivery.py



The generation scripts intentionally refuse to overwrite

existing outputs.



The external graph snapshot must be available at the

location defined in experiment\_config.json.



\## 11. Holdout and Research Integrity



No hospital test labels or test features were generated

by the protocol-alignment scripts.



The original test OD pairs, scenarios, seeds, and checksums

remain unchanged.



The earlier A03 benchmark used the existing held-out

hospital scenarios before this protocol-alignment release.



Therefore, this corrective release must be reviewed by

the team before any new model is used in the official

evaluation.



No claim is made that technical validation alone restores

the independence of a previously inspected test set.



The team must document deviations, previous holdout

exposure, and the scientific decision before D05.



No GO/NO-GO decision is implied by this package.



\## 12. Data Source and License



Road data source: OpenStreetMap contributors.



Extraction service: Overpass API.



Road database license: ODbL 1.0.



https://www.openstreetmap.org/copyright



Original repository:



https://github.com/Anatralmao/ambulance



Traffic conditions are simulated.



The dataset does not represent real-time traffic,

observed ambulance ETA, or validated emergency vehicle

access.



Graph provenance, hospital sources, and known limitations

remain documented in the original snapshot artifacts.



