

\# D04 — Protocol-Aligned CPU Regression and Real-Graph Pilot



\## 1. Overview



This delivery contains the protocol-aligned machine learning

model for the Hanoi ambulance pathfinding research project.



D04 trains a CPU-based regression model to estimate remaining

travel time and provides a reference runtime for integrating

the learned heuristic into A\*-ML.



The delivery also includes validation metrics, runtime tests,

a preliminary real-graph pilot, reproducibility evidence,

environment information, and a Gate review report.



This version supersedes the previous nine-feature D04 model

for protocol-aligned experiments.



\## 2. Delivery Status



| Component | Status |

|---|---|

| D03 protocol-aligned inputs | PASS |

| CPU model training | Completed |

| Validation evaluation | Completed |

| Model reproducibility | PASS |

| Model schema | Completed |

| Standalone runtime interface | PASS |

| Validation real-graph pilot | 45/45 PASS |

| Pilot result verification | PASS |

| Pilot reproducibility | PASS |

| Official A03 runner integration | Pending verification |

| Official GO/NO-GO decision | Pending team review |



The standalone technical evidence is complete.



The preliminary pilot is not a replacement for the official

A03 common-runner integration gate.



See `D04\_GATE\_REPORT.md` for the complete review.



\## 3. Frozen Road Graph



All experiments use the same Hanoi road graph:



\- Snapshot: hanoi-road-snapshot-candidate-v1

\- Source: OpenStreetMap contributors

\- Extraction service: Overpass API

\- Database license: ODbL 1.0

\- Nodes: 37,941

\- Road records: 40,901

\- Directed arcs: 74,866



Graph file:



&#x20;   hanoi-road-graph.json



SHA256:



&#x20;   7a160ba119536bc9095976a6ed552ffb5618f334f2ea13b207da593267bda1b0



The graph content, hospital goals, test OD pairs and frozen

traffic events are unchanged from the earlier data deliveries.



The current snapshot approval status must be checked against

the team approval record and snapshot metadata before official

main experiments.



\## 4. Training and Validation Data



The model uses the protocol-aligned D03 delivery:



&#x20;   ambulance-d03-protocol-v1



Dataset separation:



| Split | Goals | Samples |

|---|---:|---:|

| Training | 20 surrogate goals | 29,250 |

| Validation | 5 surrogate goals | 7,500 |

| Hospital test | 3 hospital goals | Not used for fitting |



Random seeds:



\- Training: 20261217

\- Validation: 20261218

\- Test: 20261215



Each surrogate goal/scenario group contributes at most

500 reachable non-goal nodes, sampled according to the

protocol-defined distance stratification.



Some training groups contain fewer than 500 eligible nodes.

Consequently, the total training sample count is 29,250 rather

than 30,000.



No oversampling is performed.



Training labels are exact remaining travel times obtained

using reverse Dijkstra on the corresponding directed

scenario graph.



Validation is not used to fit the model.



\## 5. Regression Model



Model file:



&#x20;   model.joblib



Algorithm:



&#x20;   HistGradientBoostingRegressor



Framework:



&#x20;   scikit-learn



Configuration:



| Parameter | Value |

|---|---|

| max\_iter | 100 |

| learning\_rate | 0.1 |

| max\_leaf\_nodes | 15 |

| min\_samples\_leaf | 20 |

| early\_stopping | False |

| random\_state | 20261217 |

| loss | squared\_error |

| Target unit | Seconds |

| CPU thread limit | 6 |



The exact fitted model parameters and artifact SHA256 values

are recorded in:



&#x20;   training\_summary.json

&#x20;   model\_schema.json



The model estimates remaining travel time, rather than

predicting an entire route directly.



\## 6. Feature Schema



The model uses exactly 13 numeric input features in the

following order:



1\. h\_geo\_s

2\. haversine\_km

3\. abs\_delta\_lat\_deg

4\. abs\_delta\_lng\_deg

5\. open\_out\_degree

6\. open\_in\_degree

7\. mean\_out\_cost\_s

8\. slow\_edge\_count

9\. closed\_edge\_count

10\. is\_normal

11\. is\_congestion

12\. is\_closure

13\. nearest\_affected\_endpoint\_km



Input dtype: float64.



No additional feature normalization is used.



The runtime feature extractor is a byte-identical copy of

D03's protocol\_feature\_extractor source file, whose actual

filename in D03 is:



&#x20;   feature\_extractor\_protocol.py



It is exposed in the D04 runtime as:



&#x20;   feature\_extractor.py



Similarly, D03's protocol\_feature\_manifest.json is copied

as feature\_manifest.json.



These runtime aliases preserve the original D03 content

and checksums.



The event scenario must be explicit, including cases where

the affected-edge lists happen to be empty.



\## 7. Runtime Contract



The reference runtime implements the following rules:



\- h\_ML(goal) = 0 without model inference.

\- Nonfinite predictions fall back to h\_geo.

\- Negative predictions are clamped to zero.

\- Invalid or nonfinite input features are rejected.

\- Predictions are cached within a single routing query.

\- A new query starts with an empty prediction cache.

\- Feature extraction and model inference are timed separately.

\- Model predictions and cache hits are counted.



The routing algorithm must allow reopening when an improved

g-cost is found and discard stale heap entries.



A\*-ML is an approximate method.



No general admissibility, optimality or suboptimality-bound

guarantee is claimed for the learned heuristic.



Shared scenario costs:



\- Normal speed: 40 km/h.

\- Congestion speed: 12 km/h.

\- Closed directed edges: excluded.

\- Edge time: 3600 \* distance\_km / speed\_kmh.



Traffic events are simulated, not live traffic observations.



\## 8. Validation Evidence



The model is evaluated using 7,500 sampled validation nodes

from five surrogate goals and 15 goal/scenario groups.



Metrics include:



\- MAE.

\- RMSE.

\- Overestimation rate.

\- Maximum overestimation.

\- Nonfinite and negative prediction counts.

\- Geographic heuristic comparison.

\- Batch prediction time.



See:



&#x20;   validation\_metrics.json

&#x20;   validation\_by\_group.csv

&#x20;   validation\_predictions.csv.gz



The validation report uses an overestimation tolerance

of 1e-6 seconds.



Model reproducibility is verified by fitting a fresh model

with the same data, configuration and seed, and comparing

all 7,500 validation predictions.



See:



&#x20;   reproducibility\_check.json



\## 9. Preliminary Real-Graph Pilot



The real-graph pilot reuses the original three validation OD

pairs:



\- VA01-reference

\- VA02-reference

\- VA03-reference



Each OD pair is evaluated under three scenarios:



\- Normal.

\- Congestion.

\- Closure.



Five configurations are evaluated once per OD/scenario:



\- Dijkstra.

\- A\*.

\- WA\*-1.5.

\- WA\*-2.0.

\- A\*-ML.



Total execution count:



&#x20;   3 OD x 3 scenarios x 5 configurations = 45 runs



All 45 routes passed correctness checks.



The execution order is frozen using validation seed 20261218

and shuffled within each OD/scenario block.



\### Pilot Results



| Algorithm | Mean gap (%) | Max gap (%) | Mean expansions | Mean query (ms) | Optimal matches |

|---|---:|---:|---:|---:|---:|

| Dijkstra | 0.0000 | 0.0000 | 24807.89 | 99.93 | 9/9 |

| A\* | 0.0000 | 0.0000 | 4815.00 | 163.52 | 9/9 |

| WA\*-1.5 | 0.9506 | 2.6019 | 1178.33 | 135.60 | 2/9 |

| WA\*-2.0 | 3.8956 | 7.0866 | 733.00 | 144.21 | 0/9 |

| A\*-ML | 3.6006 | 10.4161 | 3132.78 | 2796.74 | 2/9 |



Dijkstra and A\* match the exact reverse-Dijkstra oracle in

all nine pilot scenarios.



A\*-ML reduces average node expansions by approximately

34.94% compared with A\*.



A\*-ML expands fewer nodes in seven of nine paired scenarios,

but is slower than A\* in all nine scenarios.



This pilot does not establish ML superiority.



\### Cache and Inference Diagnostics



\- Actual model predictions: 20,206

\- Cache hits: 10,889

\- Cache hit rate: 35.0185%

\- Total inference time: 22,999.1551 ms

\- Total feature extraction time: 391.9132 ms

\- Inference share of ML query time: 91.3729%

\- Feature extraction share: 1.5570%



The cache hit rate excludes goal shortcuts.



Cache reuse is verified, but this experiment does not isolate

the wall-clock benefit of caching.



\## 10. Environment and Feasibility



Original pilot environment:



\- CPU: AMD Ryzen 5 7640HS

\- Physical cores: 6

\- Logical threads: 12

\- System RAM: approximately 31.29 GiB

\- Python: 3.13.14

\- CPU thread limit: 6



Original pilot measurements:



\- Total execution time: 31.843 seconds

\- Sampled peak process RSS: 280.67 MiB

\- Correctness passed: 45/45

\- Failed runs: 0



These measurements describe the pilot on the current

machine. They do not establish full-scale benchmark runtime.



Exact dependency versions are recorded in:



&#x20;   requirements-d04-protocol.txt



See pilot\_environment.json and pilot\_reproducibility.json

for environment and replay evidence.



\## 11. Main Delivery Files



\### Model and runtime



\- model.joblib

\- model\_schema.json

\- feature\_extractor.py

\- feature\_manifest.json

\- generate\_events.py

\- protocol\_runtime.py



\### Training and validation



\- train\_protocol\_model.py

\- training\_summary.json

\- training.log

\- evaluate\_protocol\_model.py

\- validation\_metrics.json

\- validation\_by\_group.csv

\- validation\_predictions.csv.gz

\- validation.log

\- verify\_protocol\_reproducibility.py

\- reproducibility\_check.json

\- reproducibility.log



\### Runtime verification



\- create\_protocol\_model\_schema.py

\- runtime\_interface\_validation.json

\- runtime\_interface\_validation.log



\### Frozen pilot inputs



\- pilot\_cases.json

\- pilot\_scenarios.json

\- pilot\_oracles.json

\- pilot\_protocol.json



\### Pilot execution and analysis



\- freeze\_protocol\_pilot.py

\- run\_protocol\_pilot.py

\- pilot\_results.csv

\- pilot\_routes.jsonl

\- pilot\_failures.jsonl

\- pilot\_environment.json

\- pilot\_summary.json

\- pilot.log

\- analyze\_protocol\_pilot.py

\- pilot\_algorithm\_summary.csv

\- pilot\_ml\_vs\_astar.csv

\- pilot\_analysis.json

\- pilot\_analysis.log



\### Pilot reproducibility



\- verify\_protocol\_pilot\_reproducibility.py

\- pilot\_reproducibility.json

\- pilot\_reproducibility.log

\- replay evidence



\### Documentation and verification



\- D04\_GATE\_REPORT.md

\- create\_protocol\_gate\_report.py

\- requirements-d04-protocol.txt

\- README.md

\- Delivery manifest and SHA256 inventory



The delivery manifest is the authoritative inventory of

packaged files.



\## 12. External Dependencies and Folder Layout



The D04 delivery does not duplicate the complete road graph,

D03 datasets or the full A02 repository.



For reproduction, use the following sibling directory layout:



&#x20;   Documents/

&#x20;       hanoi-road-snapshot-candidate-v1/

&#x20;       ambulance-d03-protocol-v1/

&#x20;       ambulance-a02-reference/

&#x20;       ambulance-d04-protocol-v1/



The aligned A02 baseline is pinned to commit:



&#x20;   00991a279a812280da66ee122793fc8002b0af09



The A02 source checksum is also recorded in pilot\_protocol.json.



The required A02 commit may be restored from the team

repository or the A02 alignment bundle. An incremental bundle

requires its prerequisite base commit.



Use a dedicated reference checkout rather than modifying a

team member's active development branch.



The original D04 folder is additionally required only when

regenerating the pilot freeze through freeze\_protocol\_pilot.py,

because that script compares the selected validation inputs

against the original pilot.



It is not required for replaying the already frozen pilot.



\## 13. Reproduction Instructions



Use only model artifacts from trusted project deliveries.



Create a Python virtual environment with the matching

Python version and install the recorded dependencies:



&#x20;   python -m venv .venv

&#x20;   .venv\\Scripts\\activate.bat

&#x20;   python -m pip install -r requirements-d04-protocol.txt

&#x20;   python -m pip check



Verify the runtime interface:



&#x20;   python -B protocol\_runtime.py



Verify model reproducibility:



&#x20;   python -B verify\_protocol\_reproducibility.py



Analyze the existing pilot results:



&#x20;   python -B analyze\_protocol\_pilot.py



To replay the frozen pilot:



&#x20;   python -B verify\_protocol\_pilot\_reproducibility.py



The replay program creates a separate sibling directory:



&#x20;   ambulance-d04-protocol-v1-pilot-replay



The replay directory must be absent or empty before running.



The original pilot outputs are preserved.



Do not rerun the pilot execution script directly in the

original output directory, because the program intentionally

rejects existing result files.



For retraining, use a fresh working directory and the

original D03 protocol-aligned data.



Do not overwrite the delivered model and frozen evidence.



\## 14. A03 Integration Requirements



The previous A03 interface expects nine features.



The final common runner must be aligned to this version:



\- Accept the protocol-aligned 13-feature schema.

\- Verify the new model SHA256.

\- Verify feature extractor and dependency checksums.

\- Preserve the exact feature order.

\- Pass the explicit scenario field.

\- Preserve per-query cache isolation.

\- Preserve zero-goal, nonfinite and negative rules.

\- Preserve shared cost and reopen behavior.

\- Record feature and inference timing.

\- Verify route validity and oracle agreement.



The standalone D04 runtime is a reference implementation.

Official integration tests must be run on the final A03

common runner.



\## 15. Main Experiment Readiness



Expected main-run coverage, subject to the official gate:



\- GO: 90 OD/scenario combinations x 5 configurations

&#x20; x 3 repeats = 1,350 runs.

\- NO-GO: 90 OD/scenario combinations x 4 classical

&#x20; configurations x 3 repeats = 1,080 runs.



The team-defined fallback rules apply if a baseline

configuration fails its own correctness gate.



RQ2 experiments are separate.



D04 does not authorize starting D05 without the final

A03 integration review and official team decision.



\## 16. Research Integrity and Limitations



The new model and this pilot use train/validation data only.



Earlier project iterations exposed held-out hospital test

cases to the research team. The protocol-aligned revision

does not erase that exposure.



The team leader must document and review this limitation

before making final test evaluation claims.



No hyperparameter tuning or model selection based on

hospital test results is authorized.



The pilot contains only nine validation OD/scenario

combinations with one repetition per configuration.

Consequently, results should be treated as preliminary.



Routing uses simulated traffic and representative hospital

nodes rather than verified real-time ambulance operations.



\## 17. Conclusion



D04 protocol-aligned training, validation, standalone

runtime checks, real-graph pilot and reproducibility

verification are technically complete.



The next step is final A03 common-runner integration and

the team GO/NO-GO review before official D05 main runs.



See D04\_GATE\_REPORT.md for the detailed Gate evidence.





