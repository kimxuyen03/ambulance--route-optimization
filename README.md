# Ambulance route planner

Requires Python 3.10 or newer. Install dependencies and start the server:

```sh
python -m pip install -r requirements.txt
python main.py
```

Open http://127.0.0.1:8000. The map can be explored immediately while the
server prepares routing in the background. Drag the two markers, select
A* or Dijkstra, then choose **Find route**. Results respect the directed
edges in the supplied dataset. A missing connection is reported rather
than replaced by a demonstration route. The routing result includes estimated
travel time at a configurable fixed speed (default 40 km/h, not live traffic).
Choose a hospital case or drag endpoints, set vehicle speed, and optionally select
one simulated peak-traffic case for the selected hospital route. Event speeds are
test assumptions; all other roads have no live speed data and use the assumed speed.
The peak-hour option applies 12 km/h to a five-edge corridor matching the selected
hospital case (TC01, TC02, or TC03). Random closure selects two candidate roads with a
fixed per-case seed and fixes every remaining road at 40 km/h. Both modes
compare ETA and distance with baseline. Scenario edges missing from a refreshed
OSM graph are skipped; road closure requires at least two available candidate roads.
Use Pause/Resume, Replay, Reset and playback 1×/10×/60×; playback does not change ETA.

The browser no longer downloads the full road graph or draws every edge.
At startup, the backend fetches the Hanoi road graph from the Overpass API and
caches it for 24 hours under `.cache/osm`. If Overpass is unavailable, it logs
the failure and uses a stale cache or the bundled OSM graph. It builds
a compact sparse graph and indexes connected nodes on a sphere for nearest
node queries. Parallel edges retain their minimum cost. A* uses a chord
distance lower bound scaled to the dataset's edge weights.
Road data is © OpenStreetMap contributors.

The first startup builds a binary cache under `.cache/routing`. Subsequent
startups reuse it and rebuild the spatial index. Changing the JSON's size
or modification time invalidates the cache. Cache files can be deleted
while the server is stopped to force a rebuild. Use a single server worker
to avoid keeping multiple copies of the graph in memory. Automatic Python
reload is disabled; restart the server after editing backend code.

API endpoints:

- `GET /api/test-cases`: three hospital cases; N1 obstacle samples remain reference data.
- `GET /api/traffic-scenarios`: TC01-TC03 peak-traffic and seeded road-closure cases.
- `GET /api/network/status`: `loading`, `ready`, or `error`.
- `GET /api/nearest?lat=21.03&lng=105.85`: nearest node belonging to a road.
- `POST /api/route`: JSON with `start` and `goal` objects containing `lat`
  and `lng`, plus `algorithm` (`astar` or `dijkstra`) and optional positive,
  finite `speed_kmh` (default 40), optional `traffic_scenario_id`, and optional
  `objective` (`distance` or `time`). Returns route
  coordinates, distance, snapped endpoints, assumed speed, segment distances,
  directed segment node pairs, speeds and durations, per-segment speed sources,
  and total ETA in seconds. Omitting `objective` preserves the old behavior:
  traffic scenarios minimize ETA and requests without a scenario minimize distance.
  Returns 422 for invalid input, 503 while loading
  and 404 when no directed route exists.

Leaflet and OpenStreetMap background tiles still require internet access.
The input dataset determines which roads are usable; nearest-node snapping
does not guarantee reachability or vehicle access. The existing research
algorithms in [src/algorithms](src/algorithms) are retained independently;
the live API uses the prepared sparse graph to avoid rebuilding adjacency
lists per request.

Run backend regression tests:

```sh
python -m pip install -r requirements-dev.txt
python -B -m unittest discover -s tests -v
```

To include all three Hanoi scenarios through the API (PowerShell):

```powershell
$env:RUN_DATASET_TESTS='1'
python -B -m unittest discover -s tests -v
```

This opt-in suite verifies the simulated 12 km/h corridors and seeded two-road
closures against the TC01-TC03 routes and directed OSM edges. These are repeatable
test scenarios, not live or predicted traffic data.

To verify the loading improvement, open browser DevTools Network and reload
the page: there should be no request for `hanoi_map.json`. Routing readiness
is polled separately; route requests return only the selected path.

See [the live API contract](docs/INTERFACE.md) and [integration verification](docs/n2buoi1.md).
N1 hospital verification sources are still pending. Scenario TC03 snaps its
start about 385 m; snapping does not establish ambulance access to a hospital.


## A03 classical benchmark runner

The A03 runner reads the frozen D03 `cases.json`, `scenarios.json`,
`event_manifest.json`, and `test_freeze_manifest.json` without regenerating
or modifying them. It verifies the graph SHA-256 and D03 input checksums,
then runs Dijkstra, A*, and Weighted A* on the same OD/event/cost input.

The runner uses the current A02 `directed_edge_id` / `directed_edge_ids` contract.
It validates every returned directed edge, rejects closed edges, recomputes route
cost, distance and ETA, retains `no_route` cases, and writes raw CSV rows including
graph/event identifiers, A02 search diagnostics and errors. `runtime_ms` covers
the complete A02 `search()` call (including its heuristic preparation);
`heuristic_prepare_ms` records that preparation as a separate diagnostic. Four repeats over
90 scenarios and three algorithms produce 1,080 rows.

The D02 snapshot in this repository is currently marked `candidate`.
It is not an approved official benchmark graph. The explicit
`--allow-candidate-snapshot` flag is required for internal smoke tests and
pilot review; outputs from that graph must not be reported as official results.

Example PowerShell smoke run (after extracting the D03 ZIP):

```powershell
python -m src.runner `
  --graph "data/hanoi-road-snapshot-candidate-v1/hanoi-road-graph.json" `
  --d03-dir "C:\\path\\to\\ambulance-d03" `
  --output "results\\a03_smoke.csv" `
  --allow-candidate-snapshot `
  --repeats 1 `
  --limit-scenarios 3
```

Run all 90 scenarios with four repeats only after the smoke run and data
approval:

```powershell
python -m src.runner `
  --graph "data/hanoi-road-snapshot-candidate-v1/hanoi-road-graph.json" `
  --d03-dir "C:\\path\\to\\ambulance-d03" `
  --output "results\\a03_classical_raw.csv" `
  --allow-candidate-snapshot
```

The raw run-level output is generated locally as `results/a03_classical_raw.csv`.
The aggregated results are committed as
[`results/a03_classical_summary.csv`](results/a03_classical_summary.csv), and the
full interpretation is available in
[`docs/A03_CLASSICAL_BENCHMARK_REPORT.md`](docs/A03_CLASSICAL_BENCHMARK_REPORT.md).

This A03 runner currently freezes the three classical configurations. The A02
ML integration modules and D04 schemas are present in the branch, but A*-ML is
not included in this classical runner until the D04 runtime artifacts and the
group's GO decision are supplied and separately validated.
