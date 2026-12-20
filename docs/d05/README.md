# D05 — Main Benchmark and RQ2 Experiments

## 1. Overview

This delivery contains the official main benchmark
and separate RQ2 experiments for the Hanoi ambulance
routing research project.

Task: D05

Protocol: L03 v1.0

Execution date: 2026-12-20

Gate decision: GO

Execution status: Completed

D05 verification status: PASS

Independent A04 review: Pending

The purpose of D05 is to execute the frozen
experimental protocol and deliver complete raw
results, prediction diagnostics, route records,
failure records, and reproducibility evidence.

No model tuning or test-driven parameter adjustment
was performed during D05.

## 2. Dependencies

D05 uses the following upstream deliveries:

\- D01: Frozen Hanoi road graph.
\- D02: Verified hospital representative nodes.
\- D03: Protocol-aligned OD/event freeze and ML data.
\- D04: Protocol-aligned trained regression model.
\- A02: Routing algorithms and common cost model.
\- A03: Protocol-aligned common benchmark runner.

### A03 release commit

ccd23734237a325377b392d6faaa83b24751c070

### Frozen graph SHA-256

7a160ba119536bc9095976a6ed552ffb5618f334f2ea13b207da593267bda1b0

### D04 model SHA-256

ce8e59b8e19fe5ec309006a05da8778ebc975073a8c896c031244084c60b5db2

### Frozen test manifest SHA-256

761a6fcdaee2bfb3300a92736b870f97a0dbf14a6ef9a57e331deecccf895025

### Approved Gate record SHA-256

8180c09f12f0b4cad24f842a23270ccb7d07c46d7e3e185cf08370f89ef3ffc4

All experiments use the approved frozen graph.

The original graph content was not modified when
the candidate snapshot was approved.

## 3. Graph and Test Dataset

| Property | Value |
|---|---:|
| Graph nodes | 37,941 |
| Road records | 40,901 |
| Directed edges | 74,866 |
| Hospital test goals | 3 |
| Test OD pairs | 30 |
| Traffic scenarios per OD pair | 3 |
| Total OD/scenario pairs | 90 |
| Reachable OD/scenario pairs | 87 |
| Unreachable OD/scenario pairs | 3 |

The test hospitals are Bach Mai Hospital,
Vietnam-Germany Hospital, and Saint Paul General
Hospital.

The three traffic scenarios are:

\- Normal
\- Congestion
\- Closure

Normal speed: 40 km/h.

Congestion speed: 12 km/h on affected directed edges.

Closed directed edges are excluded from routing.

Traffic conditions are simulated.

The test OD pairs and events were frozen in D03
and were not regenerated for D05.

## 4. Gate Decision

The GO decision permits both classical and ML-guided
configurations in the official main benchmark.

The approved Gate record documents the decision,
input integrity, release identity, and historical
test exposure review.

Before main execution, the following evidence
was checked:

\- Frozen graph integrity.
\- Frozen OD/event integrity.
\- Train/validation/test goal separation.
\- Non-normal event separation.
\- D03-to-D04 training provenance.
\- D04 model reproducibility.
\- A03 common runner integration.
\- Validation pilot correctness.
\- Execution feasibility.

The Gate does not require A\*-ML to outperform
classical algorithms.

Negative ML results must be retained.

## 5. Main Benchmark Design

The main objective is minimum estimated travel time.

Five configurations are evaluated:

| Configuration | Weight |
|---|---:|
| Dijkstra | 1.0 |
| A\* | 1.0 |
| WA\*-1.5 | 1.5 |
| WA\*-2.0 | 2.0 |
| A\*-ML | 1.0 |

Each configuration is evaluated on every frozen
OD/scenario pair with three repetitions.

Total planned runs:

30 OD pairs x 3 scenarios x 5 configurations
x 3 repetitions = 1,350 runs.

The experiment uses the protocol-aligned common
runner from the frozen A03 release.

Dijkstra provides the optimal travel-time reference
for each OD/scenario/repeat block.

A\*-ML is treated as approximate routing.

No admissibility or optimality guarantee is claimed
for the learned heuristic.

## 6. Main Benchmark Results

| Property | Value |
|---|---:|
| Planned runs | 1,350 |
| Completed runs | 1,350 |
| Correctness checks passed | 1,350 |
| Failed runs | 0 |
| Reachable runs | 1,305 |
| No-route runs | 45 |
| Runtime including setup | 928.632 s |
| Sampled peak process RAM | 307.76 MiB |
| CPU thread limit | 6 |

Each configuration contains 270 runs:

\- 261 reachable runs.
\- 9 no-route runs.

The 45 no-route runs correspond to three frozen
unreachable OD/scenario pairs evaluated using five
configurations and three repetitions.

These no-route results are valid experimental
outcomes and are not removed.

The main runner completed all planned runs.

All D05 main verification checks passed.

Dijkstra and geographic A\* matched the optimal
reference cost for all reachable main runs.

Correctness PASS for approximate algorithms does
not imply that every returned route is optimal.

The detailed runtime, expansion, ETA gap, reopening,
inference, and cache diagnostics are retained in
the main raw results.

Final comparative performance aggregation belongs
to D06 after the independent A04 review.

## 7. Prediction Diagnostics

Prediction diagnostics use the first repeat of
each reachable OD/scenario pair.

Denominator: 87 unique reachable OD/scenario pairs.

| Metric | A\*-ML | Geographic heuristic |
|---|---:|---:|
| MAE (s) | 46.2750 | 109.6565 |
| RMSE (s) | 60.4644 | 132.9233 |
| Overestimation rate (%) | 80.4598 | 0.0000 |
| Maximum overestimation (s) | 127.6683 | 0.0000 |

The learned heuristic has lower prediction error
than the geographic heuristic on these diagnostic
queries, but it frequently overestimates the
optimal remaining travel time.

Lower prediction error does not establish lower
routing runtime, better route optimality, or
heuristic admissibility.

Prediction diagnostics are distinct from the full
D03/D04 validation-feature dataset.

## 8. Separate RQ2 Experiment

### 8.1 Research question

RQ2 evaluates the difference between minimizing
travel distance and minimizing estimated travel time
under the same graph and traffic conditions.

### 8.2 Experimental design

Dijkstra is used for both objectives:

\- Minimum distance, measured in kilometers.
\- Minimum estimated travel time, measured in seconds.

Both objectives use the same:

\- Frozen graph.
\- OD pair.
\- Traffic event.
\- Directed-edge availability.
\- Simulated speed settings.

One deterministic search is performed per
OD/scenario/objective.

Total searches:

90 OD/scenario pairs x 2 objectives = 180 searches.

The experiment is separate from the 1,350 main runs.

ML is not used in RQ2.

RQ2 is designed to compare objective-specific route
quality, not repeated runtime stability.

### 8.3 RQ2 execution results

| Property | Value |
|---|---:|
| Total searches | 180 |
| Reachable searches | 174 |
| No-route searches | 6 |
| OD/scenario pairs | 90 |
| Reachable pairs | 87 |
| No-route pairs | 3 |
| Failure records | 0 |
| Main oracle agreements | 90/90 |
| Execution time | 9.935 s |

All reachable stored routes were checked and their
distance, ETA, and objective cost were recalculated.

All RQ2 time-optimal results were compared against
the three corresponding Dijkstra repetitions in
the main benchmark.

Total main oracle comparisons: 270.

### 8.4 RQ2 comparison metrics

ETA saved is defined as:

ETA of distance-optimal route
minus ETA of time-optimal route.

ETA saved percentage is calculated relative to
the ETA of the distance-optimal route.

Extra distance is defined as:

Distance of time-optimal route
minus distance of distance-optimal route.

Extra distance percentage is calculated relative
to the distance of the distance-optimal route.

Means and medians use reachable OD/scenario pairs.

Percentage means are averages of per-pair
percentage values, not ratios of aggregate sums.

No-route cases are retained in coverage counts
but excluded from numerical ETA and distance means.

### 8.5 RQ2 results by scenario

| Scenario | Pairs | Reachable | No route | Faster | Mean ETA saved (s) | Mean extra distance (km) |
|---|---:|---:|---:|---:|---:|---:|
| Normal | 30 | 30 | 0 | 0 | 0.0000 | 0.0000 |
| Congestion | 30 | 30 | 0 | 28 | 17.0909 | 0.0415 |
| Closure | 30 | 27 | 3 | 0 | 0.0000 | 0.0000 |
| Overall | 90 | 87 | 3 | 28 | 5.8934 | 0.0143 |

### 8.6 Congestion details

| Metric | Result |
|---|---:|
| Reachable pairs | 30 |
| ETA improved pairs | 28 |
| ETA improvement rate (%) | 93.3333 |
| Mean ETA saved (s) | 17.0909 |
| Median ETA saved (s) | 12.5701 |
| Maximum ETA saved (s) | 67.4244 |
| Mean ETA saved (%) | 4.8405 |
| Longer route pairs | 28 |
| Mean extra distance (km) | 0.0415 |
| Mean extra distance (%) | 1.1187 |

### 8.7 Interpretation

Under the simulated congestion scenarios,
time-optimal routing reduces estimated travel
time in 28 of 30 cases.

The average estimated time saving is 17.09 seconds,
with an average additional travel distance of
approximately 41.5 meters.

These results demonstrate the practical trade-off
between distance and estimated travel time within
the frozen experimental setup.

In normal and closure scenarios, all available
edges use a uniform speed.

Therefore, minimizing distance and minimizing
travel time produces equivalent optimal objective
values for reachable pairs.

This does not require the selected paths to be
identical when multiple optimal paths exist.

The findings support using estimated travel time
as the primary routing objective under the
simulated congestion model.

They do not establish actual ambulance travel-time
savings in real-world traffic.

## 9. Main Benchmark Output Files

Directory: main\_go/

| File | Purpose |
|---|---|
| raw\_results.csv | All 1,350 main experiment records |
| routes.jsonl | Stored route and directed-edge records |
| failures.jsonl | Execution failure evidence |
| execution\_schedule.json | Experimental run schedule |
| execution\_summary.json | Completion and correctness summary |
| execution\_environment.json | Execution environment |
| execution\_manifest.json | Output provenance and checksums |
| prediction\_metrics.json | ML and geographic prediction diagnostics |

No failed main experiment records were reported.

The successful execution is documented by the
verified output artifacts.

A separate invocation was rejected because the
output directory already existed. That invocation
must not be counted as a failed experimental run.

## 10. RQ2 Output Files

Directory: rq2/

| File | Purpose |
|---|---|
| rq2\_raw.csv | All 180 objective-specific searches |
| rq2\_pairs.csv | All 90 paired objective comparisons |
| rq2\_routes.jsonl | Stored route records |
| rq2\_failures.jsonl | RQ2 failure evidence |
| rq2\_protocol.json | Frozen RQ2 execution settings |
| rq2\_summary.json | RQ2 execution summary |
| rq2\_manifest.json | RQ2 artifact checksums |

Additional RQ2 outputs:

\- rq2\_validation.json
\- rq2\_comparison\_summary.csv
\- rq2\_comparison\_summary.json
\- rq2.log

## 11. Verification and Supporting Scripts

The D05 supporting scripts include:

\- verify\_main\_final.py
\- run\_rq2.py
\- verify\_rq2.py
\- summarize\_rq2.py

Main verification evidence:

\- main\_verification.json

RQ2 verification evidence:

\- rq2\_validation.json

The verification records document artifact
integrity, experiment coverage, uniqueness,
oracle consistency, and paired comparison metrics.

RQ2 verification additionally recalculates the
stored reachable route metrics.

Independent A04 validation remains pending.

## 12. Execution Environment

The experiments were executed locally on Windows
using a CPU-only environment.

| Property | Value |
|---|---|
| Operating system | Windows 11 |
| Python | 3.13.14 |
| CPU | AMD Ryzen 5 7640HS |
| Physical CPU cores | 6 |
| Logical CPU threads | 12 |
| System RAM | Approximately 31.29 GiB |
| CPU thread limit | 6 |

The execution environment records and D04
dependency versions should be used for
reproduction.

Runtime depends on hardware, background processes,
software versions, and implementation overhead.

Exact wall-clock timing equality is not expected
across different machines.

## 13. Reproduction Policy

Reproduction requires:

1\. A03 release commit
&#x20;  ccd23734237a325377b392d6faaa83b24751c070.
2\. The exact frozen D01/D02 graph artifacts.
3\. The protocol-aligned D03 input artifacts.
4\. The protocol-aligned D04 model and runtime files.
5\. The approved Gate record.
6\. A compatible CPU Python environment.

The official main benchmark uses
scripts/a03\_run\_protocol\_benchmark.py
from the A03 repository with main mode and
the GO decision.

RQ2 uses run\_rq2.py with the verified main results.

Do not overwrite existing official experiment
outputs.

For reproduction, preserve the original D05
delivery and use an isolated working copy with
fresh output directories.

The verification and summary scripts can inspect
the existing results without rerunning searches.

## 14. Research Limitations

The road graph is derived from OpenStreetMap.

Traffic events and edge speeds are simulated.

Hospital goals are verified representative
road-network nodes.

Estimated route travel times are not actual
ambulance journey measurements.

Train/validation/test goal separation was verified,
as was separation of non-normal event signatures.

However, the frozen test OD/scenario set had
previous engineering benchmark exposure in A03.

According to the recorded team review, protocol
alignment changes were not selected through tuning
on prior test outcomes.

The test goals are held out from model fitting,
but the test set should not be described as a
completely unseen, never-previously-executed
benchmark.

A\*-ML is approximate and its heuristic can
overestimate the optimal remaining ETA.

Negative ML findings must be reported.

No-route outcomes must not be silently removed.

The results concern the frozen experimental
configuration and should not be generalized to
all healthcare routing or traffic conditions.

## 15. Handoff to A04 and D06

A04 should independently validate:

\- Dijkstra and geographic A\* optimality.
\- Weighted A\* and A\*-ML route gaps.
\- Directed-edge and closure validity.
\- Reachability and failure records.
\- ML inference and cache accounting.
\- Separate reference cache experiments.

D06 should use the verified D05 results and A04
evidence to report:

\- Median and p95 runtime.
\- Node expansion statistics.
\- ETA and optimality gap.
\- RQ2 paired objective comparisons.
\- ML prediction error and overestimation.
\- Inference overhead.
\- Cache diagnostics and reference results.
\- Negative findings and explicit denominators.

D05 does not replace A04 or D06.

## 16. Delivery Status

\- Main benchmark execution: PASS.
\- Main benchmark verification: PASS.
\- RQ2 execution: PASS.
\- RQ2 verification: PASS.
\- RQ2 comparison summary: PASS.
\- Independent A04 review: Pending.
\- D06 final aggregation: Pending.

Official main runs: 1,350.

Separate RQ2 searches: 180.

D05 experimental execution and local verification
are complete.

## 17. Data Attribution

Road network data: OpenStreetMap contributors.

Original data license: Open Database License
(ODbL) 1.0.

https://www.openstreetmap.org/copyright

The original graph provenance, attribution, and
snapshot metadata are retained in the upstream
D01/D02 delivery.

This package is intended for academic research
and reproducible experimental analysis.
