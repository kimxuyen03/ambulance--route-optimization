

# A03 — Protocol-Aligned Common Benchmark Runner



## 1. Overview



This release aligns A03 with the revised D03 and D04

protocol deliveries for the Hanoi ambulance routing project.



The runner provides one shared execution interface for

validation pilots and official main experiments.



It preserves the A02 routing algorithms and integrates

the protocol-aligned D04 learned heuristic.



## 2. Release Status



| Component | Status |

|---|---|

| A02 shared routing algorithms | Retained |

| Protocol 13-feature model integration | PASS |

| Feature and prediction parity | PASS |

| Runtime cache and timing | PASS |

| Protocol schedule tests | PASS |

| Common execution runner | PASS |

| Validation common-runner pilot | 45/45 PASS |

| A03/D04 pilot parity | PASS |

| Selected release regression | 13/13 suites, 65 tests PASS |

| Source checksums unchanged since pilot | PASS |

| Official main-run approval | Pending team review |



## 3. Official Entry Point



The protocol-aligned entry point is:



&#x20;   scripts/a03\_run\_protocol\_benchmark.py



The earlier a03\_run\_full\_benchmark.py implementation is

retained for historical reference and legacy compatibility.



It is not the official D05 entry point. Do not use the

legacy runner for protocol-aligned main experiments.



## 4. External Dependencies



Expected sibling folder layout:



&#x20;   Documents/

&#x20;       ambulance-a03-reference/

&#x20;       ambulance-d03-protocol-v1/

&#x20;       ambulance-d04-protocol-v1/

&#x20;       hanoi-road-snapshot-candidate-v1/



Required graph SHA256:



&#x20;   7a160ba119536bc9095976a6ed552ffb5618f334f2ea13b207da593267bda1b0



Protocol D04 model SHA256:



&#x20;   ce8e59b8e19fe5ec309006a05da8778ebc975073a8c896c031244084c60b5db2



Graph statistics:



\- Nodes: 37,941

\- Directed arcs: 74,866



D04 provides the model, feature extractor, feature manifest,

runtime dependencies and model schema.



Use the exact recorded artifact checksums.



The legacy nine-feature model remains supported for

regression compatibility only. The protocol runner requires

the protocol-aligned thirteen-feature model for A\*-ML.



## 5. Shared Routing Contract



The runner uses the same A02 search interface for:



\- Dijkstra.

\- A\*.

\- Weighted A\* with weight 1.5.

\- Weighted A\* with weight 2.0.

\- A\*-ML.



Shared routing objective:



&#x20;   Travel time in seconds



Scenario costs:



\- Normal speed: 40 km/h.

\- Congestion speed: 12 km/h.

\- Closed directed edges: excluded.



The runner verifies directed route edges and recomputes route

metrics using the same scenario cost model.



Dijkstra is the comparison oracle for each matching

OD/scenario/repeat block.



For the validation pilot, Dijkstra itself is checked against

independent reverse-Dijkstra labels.



Valid no-route cases are retained. They do not receive a

numerical optimality gap.



Dijkstra and A\* must match the exact oracle.



Approximate methods may return valid nonoptimal routes.

A\*-ML has no claimed general optimality guarantee or

suboptimality bound.



## 6. Learned Heuristic Interface



The protocol feature order contains exactly thirteen

features, verified against the model schema and D03 extractor.



The runtime implements:



\- Explicit normal/congestion/closure scenario input.

\- Zero heuristic at the goal.

\- Nonfinite prediction fallback to h\_geo.

\- Negative prediction clamping.

\- Per-query prediction cache.

\- Fresh prediction cache and counters for every query.

\- Separate feature extraction and inference timing.

\- Cache hit and model prediction counters.



The A02 search algorithm retains reopen and stale-heap

handling.



All routing queries use the same underlying graph object

within the common runner.



## 7. Experiment Schedule



| Mode | OD/scenario pairs | Configurations | Repeats | Total runs |

|---|---:|---:|---:|---:|

| PILOT | 9 | 5 | 1 | 45 |

| GO | 90 | 5 | 3 | 1350 |

| NO-GO | 90 | 4 | 3 | 1080 |

| EXACT-ONLY | 90 | 2 | 3 | 540 |



NO-GO excludes A\*-ML.



EXACT-ONLY retains Dijkstra and A\* only, subject to team

approval of the fallback.



Algorithm order is reproducibly shuffled within each

OD/scenario/repeat block.



\- Validation pilot seed: 20261218.

\- Main schedule seed: 20261215.



RQ2 is a separate experiment and is not included in these

main-run totals.



This release does not claim completion of the separate

RQ2 experimental runner.



## 8. Run the Validation Pilot



From the repository root, activate the matching Python

environment and install the dependencies recorded by D04.



Run:



&#x20;   python -B -u scripts/a03\_run\_protocol\_benchmark.py --mode pilot --output-dir docs/a03/common\_runner\_pilot\_replay



Use a new, absent or empty output directory.



The pilot reads the nine frozen validation scenarios

from D04. It does not load hospital test OD or event files.



The original verified pilot is stored in:



&#x20;   docs/a03/common\_runner\_pilot/



## 9. Validation Pilot Evidence



Common-runner pilot measurements:



\- Total runs: 45.

\- Correctness passed: 45.

\- Failed runs: 0.

\- Reachable runs: 45.

\- No-route runs: 0.

\- Total execution time: 32.672 seconds.

\- Sampled peak process RSS: 256.18 MiB.

\- CPU thread limit: 6.



All five algorithm configurations passed nine runs each.



A03/D04 pilot parity checks confirm exact route, directed

edge, node expansion and ML counter agreement.



See:



&#x20;   docs/a03/common\_runner\_pilot\_comparison.json

&#x20;   docs/a03/common\_runner\_pilot\_comparison.log



The successful pilot used the modified working source before

the release commit. The exact source hashes are recorded in:



&#x20;   docs/a03/common\_runner\_pilot/execution\_summary.json



The final release must preserve these source contents.



## 10. Prediction Metrics



Prediction metrics are computed for reachable origins only.



Timing repetitions are not independent prediction samples.

The first repeat of each reachable OD/scenario is used.



Validation pilot origin metrics:



| Metric | ML | Geographic |

|---|---:|---:|

| MAE (seconds) | 58.5560 | 98.5122 |

| RMSE (seconds) | 82.5589 | 101.4799 |

| Overestimation rate (%) | 100.0 | 0.0 |



These metrics describe only the nine reachable validation

origin/scenario combinations.



They should not be confused with the D04 regression

evaluation on 7,500 sampled validation nodes.



## 11. Main-Run Gate Protection



Official main experiments require:



1\. A team-approved Gate record.

2\. The approved A03 release commit.

3\. Matching common-runner pilot evidence.

4\. Matching source code checksums.

5\. Matching road graph and D03 test-freeze checksums.

6\. The approved D04 model hash for GO.

7\. An approved snapshot metadata record.

8\. A documented review of earlier held-out test exposure.



The runner rejects a main request without these conditions.



The following template is provided:



&#x20;   docs/a03/gate\_record.template.json



The template is NOT an approved Gate record.



The team must complete an external approval record after

review, referencing the actual final release commit.



Do not change the status to approved without authorization

from the team leader.



## 12. Main Benchmark Commands



The commands below are documentation for use AFTER approval.



GO:



&#x20;   python -B -u scripts/a03\_run\_protocol\_benchmark.py --mode main --decision GO --gate-record gate-approved.json --pilot-evidence docs/a03/common\_runner\_pilot/execution\_summary.json --output-dir results/d05\_main\_go



NO-GO:



&#x20;   python -B -u scripts/a03\_run\_protocol\_benchmark.py --mode main --decision NO-GO --gate-record gate-approved.json --pilot-evidence docs/a03/common\_runner\_pilot/execution\_summary.json --output-dir results/d05\_main\_classical



EXACT-ONLY:



&#x20;   python -B -u scripts/a03\_run\_protocol\_benchmark.py --mode main --decision EXACT-ONLY --gate-record gate-approved.json --pilot-evidence docs/a03/common\_runner\_pilot/execution\_summary.json --output-dir results/d05\_main\_exact



The approval record must match the requested decision.



If approved metadata is stored separately from the historical

snapshot metadata, supply it using the --metadata option.



The original frozen graph and D03 test data must not be

regenerated or modified.



For NO-GO and EXACT-ONLY, the runner does not load the

ML model for routing.



Do not execute the main commands before the official Gate

decision.



## 13. Raw Result Files



Each completed execution provides:



\- raw\_results.csv

\- routes.jsonl

\- failures.jsonl

\- execution\_schedule.json

\- execution\_summary.json

\- execution\_environment.json

\- prediction\_metrics.json

\- execution\_manifest.json



Raw rows preserve the algorithm, OD/scenario, repeat,

graph/model identity, status, route metrics, oracle values,

gap, timing and diagnostic counters.



Feature extraction and model inference required by routing

are included in query time.



Additional origin prediction diagnostics, route validation

and result serialization are outside measured query time.



Setup time is reported separately.



## 14. Verification Commands



Schedule tests:



&#x20;   python -B -m unittest discover -s tests -p "test\_a03\_protocol\_schedule.py" -v



Common execution tests:



&#x20;   python -B -m unittest discover -s tests -p "test\_a03\_protocol\_runner.py" -v



Both protocol test groups:



&#x20;   python -B -m unittest discover -s tests -p "test\_a03\_protocol\*.py" -v



ML integration verification:



&#x20;   python -B scripts/verify\_a03\_protocol\_ml.py



A03/D04 pilot parity verification:



&#x20;   python -B scripts/verify\_a03\_common\_pilot.py



Selected release regression:



&#x20;   python -B scripts/verify\_a03\_regression.py



The release regression completed 13 suites and 65 tests.



The real frozen test-dataset loading suite was excluded

from this pre-Gate regression.



Synthetic reachability tests verify no-route handling and

classical-only fallback without hospital test experiments.



The complete release regression evidence is stored in:



&#x20;   docs/a03/protocol\_release\_regression.json

&#x20;   docs/a03/protocol\_release\_regression.log



## 15. Research Integrity



No main hospital test benchmark was executed during

this protocol-aligned A03 integration work.



Earlier project iterations exposed held-out hospital test

cases to the research team.



That previous exposure is not removed by rebuilding the

runner or retraining with the protocol-aligned D03 data.



The official review must document the limitation and

decide the appropriate final evaluation interpretation.



The test set must not be used to tune the model, choose

hyperparameters or select a favorable algorithm.



## 16. Conclusion



The protocol-aligned A03 common runner has completed

validation integration, pilot parity and selected regression

verification.



It is technically ready for final team review.



Official GO/NO-GO authorization remains pending.



