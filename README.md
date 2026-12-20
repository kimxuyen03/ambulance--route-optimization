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


## A03 frozen benchmark and A*-ML integration

The A03 runner compares Dijkstra, A*, Weighted A*, and the D04 A*-ML heuristic
on the same frozen D03 OD/scenario inputs. It verifies D03 checksums, the D02
graph hash, the D04 model and feature-interface hashes, and the scikit-learn
runtime version before running the model.

### Benchmark design

- 30 origin-destination pairs and 90 frozen scenarios: 30 normal, 30 congestion,
  and 30 closure.
- Dijkstra, A*, and Weighted A*: four repeats each.
- A*-ML: three repeats, paired with the first three repeats of Dijkstra.
- Total: 90 × 3 classical algorithms × 4 + 90 × 1 ML algorithm × 3 =
  **1,350 rows**.
- The runner retains unreachable outcomes as `no_route`; they are not counted
  as algorithm crashes or silently removed.

The A*-ML CSV records total runtime, query preparation time, feature-extraction
time, model-inference time, prediction/fallback counters, search diagnostics,
and empirical path-cost gap against the matching Dijkstra result. Numerical
library thread pools are limited to one thread during the ML runs because the
model is queried one feature row at a time.

### Local reproduction

Extract the D03 and D04 ZIP packages into local folders, then run:

```bash
python -m pip install numpy joblib threadpoolctl scikit-learn==1.10.0
python -B scripts/a03_run_full_benchmark.py \
  --graph data/hanoi-road-snapshot-candidate-v1/hanoi-road-graph.json \
  --d03-dir "/path/to/ambulance-d03" \
  --d04-dir "/path/to/ambulance-d04" \
  --output-dir results/a03-full-benchmark \
  --repeats 4 \
  --ml-repeats 3 \
  --allow-candidate-snapshot
```

Run the focused routing regression tests with:

```bash
python -B -m unittest discover -s tests -p "test_a02_ml_search.py" -v
python -B -m unittest discover -s tests -p "test_a03_runner.py" -v
python -B -m unittest discover -s tests -p "test_a03_ml_timing.py" -v
```

### GitHub Actions evidence

The workflow downloads D03 and D04 to temporary runner storage, verifies
archive integrity and file hashes, runs routing regression tests and the real
D04 integration pilot, then runs the full benchmark. It uploads only the
package inventory and CSV/JSON evidence; the original D03/D04 ZIP packages and
trained model are not committed or uploaded as benchmark artifacts.

The road graph currently has status **candidate**. Results generated with the
candidate flag are internal validation evidence, not approved official Hanoi
benchmark results. D04 does not guarantee an admissible heuristic, optimal
A*-ML paths, or a suboptimality bound. Report empirical path-cost gaps rather
than claiming optimality.
