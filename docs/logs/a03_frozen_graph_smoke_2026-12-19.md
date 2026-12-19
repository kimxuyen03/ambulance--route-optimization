# A03 frozen-graph smoke verification

Date: 2026-12-19
Branch: `feature/A03-temporal-data-pipeline`
Smoke-test commit: `f65a907003b8be91476eff8d955d7c4c207583d6`
Workflow run: https://github.com/kimxuyen03/ambulance--route-optimization/actions/runs/50478595099

## Scope

The current classical A03 runner was executed against the repository's real D02 Hanoi candidate graph. This is a graph-level smoke test using one deterministic OD pair selected from the first hospital's snapped node. It is not the frozen D03 90-scenario integration benchmark.

## Frozen graph integrity

- Snapshot status: candidate (not formally approved)
- SHA-256: `7a160ba119536bc9095976a6ed552ffb5618f334f2ea13b207da593267bda1b0`
- Nodes: 37,941
- Directed edges: 74,866
- Hospital start node: `node_7707090492`
- Deterministic reachable goal: `node_11072915222`

## Runner outcome

| Algorithm | Status | Runtime (ms) | Expansions | Cost | Distance (km) | ETA (s) | Gap (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Dijkstra | ok | 0.290 | 75 | 26.63148 | 0.295905 | 26.63148 | 0 |
| A* | ok | 124.140 | 18 | 26.63148 | 0.295905 | 26.63148 | 0 |
| Weighted A* | ok | 121.098 | 9 | 26.63148 | 0.295905 | 26.63148 | 0 |

All three algorithms returned status `ok`; the runner wrote three raw CSV rows and uploaded both CSV and summary as the workflow artifact.

## Existing benchmark evidence (separate, historical)

The repository also contains `results/a03_classical_raw.csv` with 1,080 rows (1,044 `ok`, 36 `no_route`; 360 rows per algorithm; four repeats). Its schema contains `shared_heuristic_prep_ms`, while the current runner uses `heuristic_prepare_ms`. Therefore this committed CSV/report is historical evidence from a prior runner version and is not represented as a fresh reproduction by the current workflow.

## Remaining blockers / acceptance

1. The D02 graph is explicitly marked `candidate`; internal smoke-test opt-in does not constitute team approval.
2. The repository does not contain the four frozen D03 files (`cases.json`, `scenarios.json`, `event_manifest.json`, `test_freeze_manifest.json`). The 90-scenario / 1,080-run benchmark has not been reproduced by the current runner in this workflow.
3. A*-ML remains excluded pending D04 runtime artifacts and the group's GO decision. D04 is not required for the classical runner.
4. A03 can be called classical-runner smoke-tested, but the full D03 integration/benchmark and ML decision gates remain pending.
