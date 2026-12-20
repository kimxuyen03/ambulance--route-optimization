\# A02 — Classical Baselines and ML Routing Interface



\## 1. Overview



A02 provides the research routing algorithms and interfaces

used in the ambulance route optimization project.



The module is designed to support controlled and reproducible

experiments on a frozen road graph.



It is separate from the live application routing backend.



Supported algorithm configurations:



\- Dijkstra.

\- A\*.

\- Weighted A\*.

\- A\*-ML using the trained D04 regression model.



The main purposes of A02 are to:



\- Provide a common graph representation.

\- Define a consistent routing cost model.

\- Implement classical shortest-path baselines.

\- Provide a geographic heuristic.

\- Support integration with a learned heuristic.

\- Verify routing correctness using Dijkstra as an oracle.

\- Produce reproducible pilot results.



\## 2. Source Version and Alignment



Original A02 branch:



feature/A02-baseline-pilot



Original A02 commit:



7d9b66d863e4f9738756a10765fceb88062027df



D03-compatible implementation branch:



feature/A02-d03-alignment



Execution commit:



00991a279a812280da66ee122793fc8002b0af09



Handoff branch:



feature/A02-d03-handoff



The execution commit was used for the D04 real-graph pilot

and its independent-directory replay.



The handoff branch provides additional documentation,

classical pilot results and interface schema references.



The original execution commit must remain available for

experimental repeatability.



\## 3. Research Dependencies



| Deliverable | Purpose |

|---|---|

| D01 | Frozen Hanoi road graph |

| D02 | Hospital endpoint manifest |

| D03 | Frozen OD pairs, traffic events, labels and ML features |

| D04 | Trained ML regression model and pilot artifacts |



A02 and D04 use the same frozen graph and D03 routing

cost assumptions.



The held-out hospital test set is not used in the

validation pilot documented here.



\## 4. Frozen Road Graph



Approved graph:



hanoi-road-snapshot-candidate-v1/hanoi-road-graph.json



SHA256:



7a160ba119536bc9095976a6ed552ffb5618f334f2ea13b207da593267bda1b0



Graph statistics:



\- Nodes: 37,941.

\- Road records: 40,901.

\- Directed edges: 74,866.



The graph snapshot is supplied separately through D01.



Refer to the D01 metadata for geographic coverage,

data provenance, OpenStreetMap attribution and licensing.



The research graph is not refreshed dynamically from

Overpass during these experiments.



\## 5. Graph Adapter



Implementation:



../../src/a02\_baseline.py



The RoadGraph adapter converts the source JSON graph

into an adjacency-list representation.



Each directed edge contains:



\- Source node ID.

\- Target node ID.

\- Original road ID.

\- Directed edge ID.

\- Distance in kilometers.

\- Road metadata.



Directed edge IDs match the D03 format:



```text

<road\_index>:<road\_id>:f

<road\_index>:<road\_id>:r

```



The forward direction uses the suffix f.



The reverse direction uses the suffix r and is created

only for bidirectional road records.



Original road IDs and edge distances are preserved.



This allows traffic events to affect specific directed

edges without incorrectly changing the opposite direction.



\## 6. Shared Cost Model



Research objective:



Minimize travel time.



The cost of an available directed edge is:



```text

travel\_time\_seconds = 3600 \* distance\_km / speed\_kmh

```



Traffic assumptions:



| Scenario | Edge behavior |

|---|---|

| Normal | Available edges use 40 km/h |

| Congestion | Affected directed edges use 12 km/h |

| Closure | Closed directed edges are unavailable |



All other available edges use the normal assumed speed.



Traffic events are obtained from D03.



Example event fields:



```json

{

&#x20; "slow\_directed\_edges": \[],

&#x20; "closed\_directed\_edges": \[]

}

```



The same cost model is used by Dijkstra, A\*,

Weighted A\* and A\*-ML.



The implementation retains legacy distance-objective

support, but the aligned D03/D04 research pilot uses

the time objective.



Traffic conditions are simulated and do not represent

live traffic observations.



\## 7. Routing Algorithms



\### 7.1 Dijkstra



Dijkstra searches using accumulated path cost.



```text

priority(n) = g(n)

```



For the nonnegative time costs used in this project,

Dijkstra provides the optimal route cost for comparison.



Dijkstra is the oracle used in the pilot.



\### 7.2 A\*



A\* combines accumulated cost with the geographic

heuristic.



```text

priority(n) = g(n) + h\_geo(n)

```



The geographic heuristic uses scaled Haversine distance.



The distance scale is computed conservatively from

the actual graph edge weights.



Under the fixed D03 speed assumptions, the time heuristic

is consistent with the D03 feature definition.



\### 7.3 Weighted A\*



Weighted A\* increases the influence of the geographic

heuristic.



```text

priority(n) = g(n) + w \* h\_geo(n)

```



Pilot configurations:



\- w = 1.5.

\- w = 2.0.



These configurations evaluate the trade-off between

search effort and returned route cost.



\### 7.4 A\*-ML



A\*-ML uses an estimated remaining travel time predicted

by the D04 regression model.



```text

priority(n) = g(n) + h\_ML(n)

```



The trained ML model uses the original D03 feature

extractor.



The learned heuristic may overestimate the optimal

remaining cost.



Therefore, admissibility, optimality and an approximation

bound are not claimed for A\*-ML.



\## 8. ML Interface



Implementations:



\- ../../src/ml\_heuristic.py

\- ../../src/ml\_integration.py



Interface schema:



\- ml\_interface\_schema.json



Model and feature references:



\- d04\_model\_schema.json

\- d03\_feature\_manifest.json



These reference documents are exact copies of the

corresponding verified D04 artifacts.



The actual model and runtime dependencies are delivered

through D04, not stored in this A02 documentation folder.



\### Input feature order



| Position | Feature |

|---:|---|

| 1 | h\_geo\_s |

| 2 | delta\_lat\_deg |

| 3 | delta\_lng\_deg |

| 4 | open\_in\_degree |

| 5 | open\_out\_degree |

| 6 | mean\_out\_cost\_s |

| 7 | slow\_edge\_count |

| 8 | closed\_edge\_count |

| 9 | nearest\_affected\_edge\_km |



Input dtype: float64.



Feature vector size: 9.



Output: estimated remaining travel time in seconds.



\### Runtime contract



\- h\_ML(goal) must equal zero.

\- Invalid feature vectors are rejected.

\- Negative predictions are clamped to zero.

\- Nonfinite predictions fall back to the geographic heuristic.

\- Improved path costs can cause nodes to be reopened.

\- Stale heap entries are skipped.

\- Each ML query uses its corresponding traffic event context.

\- Dijkstra provides the optimal-cost reference.



\## 9. Integration Entry Points



\### Load the routing engine



```python

from src.ml\_integration import MLRoutingEngine



engine = MLRoutingEngine(

&#x20;   graph\_path,

&#x20;   artifact\_dir

)

```



Arguments:



\- graph\_path: official frozen road graph.

\- artifact\_dir: D04 runtime artifact directory.



The engine verifies the graph, model artifact metadata

and runtime dependencies.



It loads the graph, trained model and original D03

feature extractor.



\### Prepare a query



```python

cost\_model, heuristic = engine.prepare\_query(

&#x20;   event,

&#x20;   goal\_id

)

```



The event is a D03 traffic scenario.



The goal ID is a node ID in the frozen road graph.



\### Execute A\*-ML



```python

from src.a02\_baseline import search



result = search(

&#x20;   engine.graph,

&#x20;   start\_id,

&#x20;   goal\_id,

&#x20;   cost\_model,

&#x20;   algorithm="astar\_ml",

&#x20;   weight=1.0,

&#x20;   ml\_heuristic=heuristic

)

```



The trained model is loaded once.



A separate query-specific traffic context and prediction

counter object are prepared for each ML query.



\## 10. Search Result Contract



Important search result fields include:



| Field | Meaning |

|---|---|

| status | Route status, including ok or no\_route |

| path | Ordered node IDs |

| road\_ids | Original road IDs |

| directed\_edge\_ids | Ordered directed edges |

| cost | Recalculated objective cost |

| eta\_s | Estimated travel time |

| distance\_km | Route distance |

| goal\_g\_cost | Search goal-cost diagnostic |

| runtime\_ms | Algorithm execution time |

| heuristic\_prepare\_ms | Heuristic preparation time included in search runtime |

| expansions | Number of non-goal expansion operations |

| unique\_expansions | Number of distinct expanded nodes |

| reopen\_count | Number of repeated expansion operations |

| stale\_pops | Number of skipped stale heap entries |

| heuristic\_calls | Number of core heuristic calls |

| heuristic\_fallbacks | Number of core heuristic fallbacks |

| negative\_clamps | Number of core negative heuristic clamps |



Expansions include repeated expansions and exclude

the goal expansion.



Runtime does not include initial graph/model loading

or external query preparation.



The D04 pilot records query preparation and total

query time separately.



ML wrapper prediction counters are recorded separately

from core search counters.



\## 11. Regression Tests



The aligned A02 implementation passed 37 tests.



The test suite covers:



\- Original classical baseline behavior.

\- Frozen snapshot integration.

\- Directed edge identity.

\- Directed edge costs.

\- Geographic heuristic consistency.

\- ML search behavior.

\- Goal-zero heuristic.

\- Nonfinite fallback and negative prediction handling.

\- Node reopening and stale heap entries.

\- Feature and prediction consistency.

\- Dijkstra oracle agreement.



\### Running the tests



Activate the D04 Python environment.



Then configure the data locations:



```cmd

set "D03\_DATA\_DIR=%USERPROFILE%\\Documents\\ambulance-d03"

set "D04\_PILOT\_DIR=%USERPROFILE%\\Documents\\ambulance-d04"

set "HANOI\_GRAPH\_PATH=%USERPROFILE%\\Documents\\hanoi-road-snapshot-candidate-v1\\hanoi-road-graph.json"

```



Navigate to the repository root:



```cmd

cd /d "%USERPROFILE%\\Documents\\ambulance-a02-reference"

```



Run:



```cmd

python -B -m unittest discover -s tests -p "test\_a02\*.py" -v

```



The original full A02 regression run reported:



```text

Ran 37 tests in 13.159s

OK

```



The real-data tests require the relevant D01, D03

and D04 files.



Skipped required tests must not be reported as

successful real-data verification.



See a02\_full\_regression.log in the D04 delivery

for the recorded test execution.



\## 12. Classical Pilot Results



The pilot includes:



\- 3 validation OD pairs.

\- 3 traffic scenarios per OD pair.

\- 4 classical algorithm configurations.

\- 1 measured repeat.



Total classical runs:



```text

3 x 3 x 4 = 36

```



Result files:



\- classical\_pilot.csv

\- classical\_pilot\_manifest.json



The 36 classical rows were extracted without metric

changes from the verified 45-run D04 pilot.



They are not an independently repeated experiment.



The source CSV, graph, execution commit and pilot

protocol checksums are recorded in the manifest.



\### Results



| Algorithm | Mean gap (%) | Max gap (%) | Mean expansions | Mean runtime (ms) |

|---|---:|---:|---:|---:|

| Dijkstra | 0.0000 | 0.0000 | 24807.89 | 109.74 |

| A\* | 0.0000 | 0.0000 | 4815.00 | 191.21 |

| Weighted A\* 1.5 | 0.9506 | 2.6019 | 1178.33 | 153.34 |

| Weighted A\* 2.0 | 3.8956 | 7.0866 | 733.00 | 139.46 |



All 36 classical runs returned valid routes.



Dijkstra and A\* matched the optimal reference cost

in all nine validation scenarios.



\### Observations



Weighted A\* reduced the number of expansion operations

but introduced nonzero route-cost gaps.



A\* expanded substantially fewer nodes than Dijkstra,

but did not achieve lower mean search runtime in this pilot.



Search runtime includes heuristic preparation costs,

so the expansion count alone does not determine runtime.



The pilot is too small to support broad statistical

performance conclusions.



\## 13. Dijkstra Oracle Verification



Forward Dijkstra was compared against D03

reverse-Dijkstra labels.



Results:



\- Scenarios checked: 9.

\- Reachable scenarios: 9.

\- Route validity: PASS.

\- Oracle agreement: PASS.



Maximum observed ETA difference:



```text

5.684341886080801e-13 seconds

```



The difference is negligible and within the specified

floating-point tolerance.



\## 14. ML Integration Verification



The original D03 feature values were compared against

features generated directly during integration.



Results:



\- Scenarios: 9.

\- Sampled feature rows: 675.

\- Maximum feature difference: 0.0.

\- Maximum prediction difference: 0.0.

\- Goal heuristic checks: 9.

\- Feature parity: PASS.

\- Prediction parity: PASS.



The complete D04 pilot returned valid routes in

45 out of 45 runs.



The same-machine replay also passed the comparisons

of route paths, numeric results and deterministic

search counters.



No hospital test data was used.



\## 15. Artifact Regeneration



From the repository root, with D04 available as a

sibling directory:



Generate the classical baseline CSV:



```cmd

python -B scripts\\export\_a02\_classical\_pilot.py

```



Generate the ML interface and schema references:



```cmd

python -B scripts\\export\_a02\_ml\_contract.py

```



These scripts verify the original D04 artifacts and

export the A02 deliverables.



They do not train a new model or rerun the pilot.



The full pilot runner is delivered with D04.



For exact reproduction of the original pilot, use the

feature/A02-d03-alignment branch at commit

00991a279a812280da66ee122793fc8002b0af09 with a clean

working tree, as required by the frozen D04 protocol.



The handoff branch is intended for documentation,

artifact review and integration.



\## 16. Limitations



\- Only nine validation scenario instances were evaluated.

\- The classical table contains one measured run per

&#x20; configuration and scenario.

\- No separate warm-up runs were used.

\- Traffic conditions are simulated.

\- A\*-ML admissibility and optimality are not guaranteed.

\- No ML theoretical approximation bound is claimed.

\- The pilot does not establish real-time deployment

&#x20; feasibility.

\- Independent cross-machine reproduction remains pending.

\- The held-out hospital benchmark has not yet been run.



\## 17. Handoff Summary



A02 deliverables:



\- Research graph adapter and cost model.

\- Classical shortest-path algorithms.

\- Geographic heuristic.

\- Learned heuristic integration.

\- Regression and oracle tests.

\- Classical pilot CSV and provenance manifest.

\- ML interface schema.

\- D04 model schema reference.

\- D03 feature manifest reference.

\- This README.



Technical status:



Implemented and verified in the D03-compatible

execution version.



Ready for team review and repository integration.

