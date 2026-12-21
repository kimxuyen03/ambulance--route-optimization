# A04 — Reverse-Dijkstra Cache Reference

- Status: **PASS**
- Dijkstra queries validated: 270/270
- Reachable / no-route: 261 / 9
- Distinct (goal, event) keys: 63
- Reuses across repeated queries: 207

## Timing (ms)

| Measurement | Median | P95 | Mean |
|---|---:|---:|---:|
| Warm lookup + reconstruction | 0.4187505 | 0.7534 | 0.4367663407407407 |
| Cold amortized per query | 71.48682572592594 | 74.05356872592593 | 50.98058432222223 |
| Dijkstra search reference | 48.05080000369344 | 133.7927000131458 | 56.571808889943725 |

- Static reverse-index build: 179.442646 ms
- All event-tree builds: 13467.388209 ms
- Cold total workload: 13764.757767 ms

## Memory

- Static reverse index retained: 8.093 MiB
- Largest event-tree incremental peak: 4.784 MiB
- Largest tree: 36867 nodes / 36866 next edges

## Limits

- Warm includes full route reconstruction; it is not lookup-only.
- Cold includes the static index, event-tree builds and warm queries.
- Event changes require another tree.
- Three repeats per OD/scenario limit reuse; do not generalize to deployment.
- Memory excludes graph/D03 loading and native allocations.
- This reference is separate from D05's timed benchmark matrix.
