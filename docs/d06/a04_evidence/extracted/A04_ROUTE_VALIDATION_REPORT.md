# A04 — Independent Route Validation

- Status: **PASS**
- Generated (UTC): 2026-12-20T14:18:55.313465+00:00
- A03 release commit: ccd23734237a325377b392d6faaa83b24751c070
- Graph SHA-256: 7a160ba119536bc9095976a6ed552ffb5618f334f2ea13b207da593267bda1b0
- D04 model SHA-256: ce8e59b8e19fe5ec309006a05da8778ebc975073a8c896c031244084c60b5db2

## 1. Coverage

| Item | Count |
|---|---:|
| Raw result rows | 1350 |
| Stored route records | 1350 |
| Frozen schedule rows | 1350 |
| OD/scenario pairs | 90 |
| Reachable records | 1305 |
| No-route records | 45 |
| Failed records | 0 |

## 2. Results by configuration

| Configuration | Rows | OK | No route | Route checks | Optimal matches | Mean gap (%) | P95 gap (%) | Max gap (%) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Dijkstra | 270 | 261 | 9 | 261 | 261 | 0.0 | 0.0 | 0.0 |
| A* | 270 | 261 | 9 | 261 | 261 | 0.0 | 0.0 | 0.0 |
| WA*-1.5 | 270 | 261 | 9 | 261 | 45 | 2.0323198011419623 | 9.536059497162986 | 15.485097672760883 |
| WA*-2.0 | 270 | 261 | 9 | 261 | 36 | 6.549531647290214 | 20.8855066674418 | 26.260260644278652 |
| A*-ML | 270 | 261 | 9 | 261 | 57 | 4.963405920965991 | 15.983217750063053 | 18.61392008034278 |

## 3. Timing and search diagnostics

| Configuration | Query median (ms) | Query P95 (ms) | Search median (ms) | Mean expansions |
|---|---:|---:|---:|---:|
| Dijkstra | 59.31265001709107 | 145.61379997758195 | 48.05080000369344 | 16782.32222222222 |
| A* | 140.69284999277443 | 249.65439998777583 | 126.98504999571014 | 4396.522222222222 |
| WA*-1.5 | 129.48380000307225 | 215.63550000428222 | 116.8828000081703 | 1387.4555555555555 |
| WA*-2.0 | 126.20980001520365 | 201.42999998643063 | 113.53294999571517 | 740.5 |
| A*-ML | 2227.696100002504 | 7643.356899992796 | 2211.3816999917617 | 2887.988888888889 |

## 4. A*-ML timing and cache reference

- Heuristic requests: 859392
- Model predictions: 609471
- Cache hits: 249921
- Cache-hit ratio: 29.081141%
- Total inference time: 726112.4199 ms
- Total feature extraction time: 12092.2102 ms
- Non-finite fallbacks: 0
- Negative clamps: 0
- D05 sampled peak RSS: 307.7578125 MiB

D05 has cache-on counters but no matched cache-disabled control; these counters do not establish a causal wall-clock speed-up or cache-only memory footprint.

## 5. Limitations

- A*-ML is approximate. D04 does not guarantee heuristic admissibility, optimality, or a formal suboptimality bound.
- D05's Gate record discloses historical exposure of the same hospital holdout in earlier A03 runs; it is not a pristine unseen test set.
- Traffic conditions are simulated; results are not observed real-world ambulance ETA.
- No-route is a valid outcome and is retained; failed or mismatched rows are not silently dropped.

## 6. Validation issues

No validation issues.
