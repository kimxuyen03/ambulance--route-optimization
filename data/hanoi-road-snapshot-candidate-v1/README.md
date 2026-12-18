# Hanoi road graph snapshot — candidate v1

Frozen OpenStreetMap-derived road network for reproducible ambulance path-finding experiments under simulated traffic conditions.

| Item | Value |
|---|---|
| Snapshot ID | `hanoi-road-snapshot-candidate-v1` |
| Status | Candidate — pending team approval |
| Graph file | `hanoi-road-graph.json` |
| Format | JSON (nodes and road records) |
| Snapshot created (UTC) | 2026-12-16T12:48:28Z |
| Coordinate reference system | EPSG:4326 (WGS 84); latitude/longitude in decimal degrees |
| Edge distance unit | Kilometers (km) |
| Intended use | Offline, repeatable routing benchmarks on a selected urban area of Hanoi, Vietnam |

This is **not** a citywide Hanoi road network, a live traffic feed, or an operational ambulance navigation system. The graph file is unchanged from the selected cache.

## 1. Data provenance and snapshot preparation

The network originates from OpenStreetMap (OSM) data processed by the previous ambulance project via its Overpass API graph builder. The snapshot was prepared by copying an existing local graph cache rather than issuing a new API request or rebuilding roads from scratch.

| Provenance field | Value |
|---|---|
| Original data source | [OpenStreetMap](https://www.openstreetmap.org/) |
| Extraction service recorded by the legacy project | [Overpass API](https://overpass-api.de/api/interpreter) |
| Previous project repository | [Anatralmao/ambulance](https://github.com/Anatralmao/ambulance) |
| Legacy cache path | `.cache/osm/hanoi-overpass-graph.json` |
| Source cache creation time (UTC, filesystem) | 2026-11-10T10:22:53Z |
| Source cache last modification time (UTC, filesystem) | 2026-11-10T10:22:54Z |
| Snapshot copy time (UTC) | 2026-12-16T12:48:28Z |
| Original OSM data timestamp / exact extraction time | Unknown; not independently verified |
| Exact historical Overpass query and generator commit | Not independently verified |

**Preparation procedure**

1. Identify the existing Overpass cache in the legacy repository. The larger bundled graph (`static/data/hanoi_map.json`) and the PBF file were not used as the input for this snapshot.
2. Inspect the JSON structure and validate node IDs, road endpoints, distances and coordinate bounds.
3. Copy the cache byte for byte into `hanoi-road-graph.json` without regenerating, filtering, sorting or rewriting the graph.
4. Compute SHA-256 for the source cache and the snapshot copy; the recorded checksums matched.
5. Record provenance, graph counts, spatial bounds, license and checksum in `metadata.json` and `SHA256SUMS.txt`.
6. Snap the three candidate hospital access locations to road-connected nodes in this same byte-identical snapshot; document source references and limitations separately.

The larger bundled graph previously inspected contained 1,203,143 nodes and 1,279,707 road records. The compact Overpass cache was selected for more practical offline experiments, as suggested in the Kickoff v0 legacy audit. It has a smaller geographic footprint; do not treat the two datasets as interchangeable.

## 2. Geographic coverage (bounding box)

The observed bounding box is computed directly from the minimum and maximum longitude and latitude of all graph nodes. Bounds are expressed in decimal degrees.

| Boundary | Observed snapshot bbox | Bbox computed from current legacy code |
|---|---:|---:|
| West (minimum longitude) | 105.817391 | 105.8295 |
| South (minimum latitude) | 20.9828088 | 20.9908 |
| East (maximum longitude) | 105.895162 | 105.8828 |
| North (maximum latitude) | 21.0574817 | 21.0533 |

Observed bbox in `[west, south, east, north]` order:

```text
[105.817391, 20.9828088, 105.895162, 21.0574817]
```

The second column is the actual spatial extent of the frozen data. The last column is the query bbox derived from the legacy code inspected during preparation, **not** a verified historical query for the cache. Overpass way queries may include referenced nodes outside the requested bbox. Accordingly, use the observed bbox when describing the stored dataset, and do not claim the exact historical extraction query is known.

## 3. Graph statistics and direction semantics

| Statistic | Value |
|---|---:|
| Nodes | 37,941 |
| Road records | 40,901 |
| One-way road records | 6,936 |
| Two-way road records | 33,965 |
| Directed arcs before parallel-edge deduplication | 74,866 |
| Directed edges loaded by Kickoff v0 `benchmark.py` | 74,866 |
| Unique ordered node-to-node pairs | 74,866 |
| Road-connected nodes | 37,941 |
| Completely isolated nodes | 0 |
| Graph file size | 13,770,058 bytes (~13.77 MB) |

A road record describes a segment between two nodes. A one-way record contributes one directed arc (`from -> to`); a two-way record contributes both directions. Therefore:

```text
directed arcs = 6,936 + 2 × 33,965 = 74,866
```

The graph is directed. A node may have incoming and/or outgoing edges without being reachable from every other node. Do not add a reverse edge for a record with `bidirectional: false`.

Observed road classifications (counts refer to road records, not directed arcs):

| highway | Road records |
|---|---:|
| service | 22,218 |
| residential | 9,551 |
| tertiary | 3,533 |
| primary | 2,323 |
| secondary | 2,229 |
| primary_link | 491 |
| trunk | 188 |
| trunk_link | 99 |
| unclassified | 93 |
| secondary_link | 82 |
| tertiary_link | 80 |
| living_street | 14 |
| **Total** | **40,901** |

These are observed OSM-derived classifications in the snapshot, not an independently validated list of roads legally accessible to ambulances.

## 4. File format and field definitions

The top-level JSON object contains exactly two arrays: `nodes` and `roads`. A node has a unique string ID and geographic coordinates. A road record identifies its endpoints by node ID, not by array index.

### Nodes

| Field | Type | Meaning |
|---|---|---|
| `id` | string | Unique node identifier |
| `lat` | number | Latitude in decimal degrees |
| `lng` | number | Longitude in decimal degrees |

### Roads

| Field | Type | Meaning |
|---|---|---|
| `id` | string | Unique road segment identifier |
| `from` | string | Origin node ID |
| `to` | string | Destination node ID |
| `distance_km` | number | Positive, finite stored segment length in km |
| `bidirectional` | boolean | `true`: both directions; `false`: only from -> to |
| `metadata` | object | OSM-derived information: `way_id`, `segment_index`, `name`, `highway`, `maxspeed`, `oneway` |

`name` and `maxspeed` may be null. The stored `maxspeed` is an OSM tag (string or null), not a measured speed or a live traffic value; the direction for routing is determined by `bidirectional`.

**Actual example from this snapshot** (only two nodes and one road shown; this is not the full dataset):

```json
{
  "nodes": [
    {"id": "node_81794516", "lat": 21.0348609, "lng": 105.853446},
    {"id": "node_84786846", "lat": 21.0338224, "lng": 105.8533936}
  ],
  "roads": [
    {
      "id": "osm_way_9656653_segment_0",
      "from": "node_81794516",
      "to": "node_84786846",
      "distance_km": 0.11560408036674683,
      "bidirectional": false,
      "metadata": {
        "way_id": 9656653,
        "segment_index": 0,
        "name": "Phố Mã Mây",
        "highway": "residential",
        "maxspeed": "50",
        "oneway": true
      }
    }
  ]
}
```

This example permits one directed traversal from the first node to the second, with a stored distance of approximately 115.60 meters. The reverse traversal is not implied.

## 5. Hospital access points and snapping

Three candidate access points are documented in `hospital_manifest.json`; corresponding evidence and limitations are in `hospital_sources.json`.

| ID | Hospital / selected access point | Selected latitude | Selected longitude | Snapped graph node ID | Snap distance |
|---|---|---:|---:|---|---:|
| H01 (TC01) | Bach Mai — Gate 1, 78 Giai Phong | 21.001949 | 105.841020 | `node_7707090492` | 3.43 m |
| H02 (TC02) | Vietnam-Germany — emergency access candidate, 12–14 Phu Doan | 21.027915 | 105.847721 | `node_8909952787` | 10.64 m |
| H03 (TC03) | Saint Paul — representative emergency access point, 59 Tran Phu | 21.031647 | 105.835604 | `node_12058600565` | 15.47 m |

Snapping selects the nearest road-connected node by Haversine geographic distance (Earth radius 6,371,000 m). Distances are straight-line geographic offsets, not driving distances. The manifest is tied to the SHA-256 of this graph.

All three selected nodes exist in the snapshot, are the nearest road-connected nodes to their stated coordinates, and have both incoming and outgoing connections. In the normal directed graph, 36,867 of 37,941 nodes (97.17%, including the destination itself) can reach each hospital node; 1,074 cannot. This reachability is defined by graph topology, before simulated closures. Retain and report unreachable cases under the agreed experimental protocol rather than silently deleting nodes.

**Evidence and limitations:** H01 gate identity is supported by recorded official sources (BM01–BM03). H02 emergency facility address is supported, but its exact gate remains unconfirmed (VD01–VD02). H03 is a representative point, not a verified exact emergency entrance (XP01–XP02). Coordinates were selected approximately using map imagery; no field survey or actual ambulance access check was performed. Refer to the source records for URLs and qualifications.

## 6. Package contents

```text
hanoi-road-snapshot-candidate-v1/
├── hanoi-road-graph.json     # Immutable snapshot used as the graph input
├── metadata.json            # Provenance, observed bbox, counts, checksums
├── SHA256SUMS.txt            # Checksum for the graph JSON
├── hospital_manifest.json   # Candidate hospital locations, snapped nodes, source IDs
├── hospital_sources.json    # Source references and verification limitations
└── README.md                # Dataset description and reproduction instructions
```

The package contains no frozen OD/event dataset, ML train/validation split, reverse-Dijkstra labels, model weights or official benchmark results. Those artifacts are produced separately under the approved experimental protocol.

## 7. Verify the graph before use (Windows PowerShell)

Open a terminal in the extracted snapshot folder. Run:

```powershell
Get-FileHash .\hanoi-road-graph.json -Algorithm SHA256
(Get-Item .\hanoi-road-graph.json).Length
Get-Content .\SHA256SUMS.txt
```

Expected SHA-256 (letter case is irrelevant):

```text
7a160ba119536bc9095976a6ed552ffb5618f334f2ea13b207da593267bda1b0
```

Expected size: `13770058` bytes. The checksum in `metadata.json`, `hospital_manifest.json` and `SHA256SUMS.txt` must match the actual graph bytes. `SHA256SUMS.txt` covers the graph file only; it is not a checksum of the entire ZIP or of the documentation.

### Confirm compatibility with the independent Kickoff v0 benchmark

Use Python 3.10+ and the extracted Kickoff v0 package. Run the following from the `ambulance_kickoff` directory containing `benchmark.py`. Replace the example path with the location of your extracted snapshot if needed.

```powershell
$snapshot = "C:\Users\admin\Documents\hanoi-road-snapshot-candidate-v1"
$graph = Join-Path $snapshot "hanoi-road-graph.json"
python -c "import json,sys; from pathlib import Path; from benchmark import Graph; g=Graph(json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))); print('Nodes:', len(g.coords)); print('Directed edges:', len(g.edges))" "$graph"
```

Expected result:

```text
Nodes: 37941
Directed edges: 74866
```

Use the fixed graph file directly; do not start the legacy server to acquire benchmark input because its cache may refresh automatically.

### Prepare a sampler-compatible hospital input (after team approval)

Kickoff v0 `sample_cases.py` accepts a JSON array with hospital `id`, `name`, `lat`, `lng`, `node_id` and `source`. The richer `hospital_manifest.json` is the evidence record and has a different schema. Derive a separate `hospitals.json` from it rather than editing the original manifest. From the Kickoff directory and with the above `$snapshot` variable:

```powershell
@'
import json
import sys
from pathlib import Path

snapshot = Path(sys.argv[1])
manifest = json.loads((snapshot / "hospital_manifest.json").read_text(encoding="utf-8"))
hospital_input = [
    {
        "id": h["hospital_id"],
        "name": h["name"],
        "lat": h["entrance_coordinates"]["lat"],
        "lng": h["entrance_coordinates"]["lng"],
        "node_id": h["snapped_node_id"],
        "source": "hospital_sources.json: " + ", ".join(h["source_ids"])
    }
    for h in manifest["hospitals"]
]
Path("hospitals.json").write_text(
    json.dumps(hospital_input, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
)
print("Wrote hospitals.json")
'@ | python - "$snapshot"
```

The sampler can then consume these inputs. In Kickoff v0 the proposed sampling settings were 10 OD pairs per hospital, seed 20261215, near/mid/far distance strata and retention of unreachable cases. Confirm the current study design before generating/freezing official OD pairs, event manifests or ML labels.

## 8. Validation results

The actual uploaded snapshot was independently checked against its documentation and loaded with the graph constructor in Kickoff Package v0 on 2026-12-17.

| Validation | Result |
|---|---|
| JSON and archive integrity | PASS |
| Actual graph SHA-256 vs all recorded graph checksums | PASS |
| Actual file size, graph counts and observed bbox vs metadata | PASS |
| Unique node IDs; unique road IDs | PASS (0 duplicates for each) |
| Valid road endpoint references | PASS (0 invalid) |
| Strictly positive, finite distances | PASS (0 invalid) |
| Valid geographic coordinates | PASS |
| One-way / two-way fields are Boolean | PASS |
| Kickoff v0 graph constructor | PASS (37,941 nodes; 74,866 directed edges) |
| Hospital node IDs, coordinates, nearest-node selection and snap distances | PASS for all three |
| Hospital source reference IDs | PASS (all references resolve in the source manifest) |

A separate temporary compatibility pilot also ran the Kickoff sampler and benchmark successfully on this graph. The benchmark executed 36 checks (3 hospital-to-hospital OD pairs × 3 simulated scenarios × 4 algorithm configurations × 1 repeat). It found routes in 32 runs and consistently reported no route for all four configurations of one closure scenario. Route validity and optimality-gap assertions passed. These were development checks only, not the official frozen test set or a research performance claim; the temporary outputs were not included in this package.

Combining local connectivity checks with topology-based hospital reachability does not validate physical ambulance access or real-world travel times.

## 9. Use in routing experiments and versioning

- Use the identical graph SHA-256 for all algorithms, OD pairs, events, features and labels belonging to this dataset version.
- Preserve source node IDs, road IDs, edge direction and the original road record order. Kickoff v0 derives directed edge IDs from the road record index, road ID and direction (`f` or `r`); reordering roads would change these IDs.
- Use separate scenario/event manifests for simulated congestion and closures. Do not modify the frozen graph JSON. The v0 benchmark assumes 40 km/h under normal conditions and 12 km/h for selected slow edges; closures remove directed edges from the permitted search. These are simulation assumptions, not a measured traffic dataset or a property of the graph itself.
- For ETA experiments, the v0 edge cost in seconds is `3600 × distance_km / assumed_speed_kmh`. Distance-objective experiments use kilometers instead. Use the same cost definition and scenario when comparing algorithms.
- Freeze OD/events and any ML splits before the official evaluation, record seeds and checksums, and prevent test leakage. The v0 benchmark generates scenarios deterministically from OD cases and a seed; verify that the eventual evaluation code consumes the approved frozen event manifest if required.
- A change to graph bytes, geometry, road ordering or connectivity requires a new snapshot version and SHA-256, followed by checks of hospital snapping, OD/events and derived artifacts. Documentation-only edits do not change the graph SHA-256.
- Record the benchmark code version/commit, graph hash, input-manifest hashes, random seeds, Python version, machine configuration and run outputs with the official experiment.

## 10. License, attribution and limitations

**Data attribution:** © OpenStreetMap contributors.

**Recorded data license:** Open Database License (ODbL) 1.0.

- OSM copyright and attribution: https://www.openstreetmap.org/copyright
- ODbL 1.0 text: https://opendatacommons.org/licenses/odbl/1-0/

Retain attribution with any data handoff. Review applicable ODbL requirements before external redistribution and verify permission to reuse any legacy software separately; the data license is not a license for the old repository's code.

Known limitations:

- The original OSM extraction timestamp, exact historical Overpass query and generator commit are unknown. Filesystem timestamps and the current-code bbox are not substitutes for these missing provenance details.
- This compact snapshot represents a selected urban area, not all of Hanoi. It may omit other roads or alternative routes outside the observed extent.
- OSM-derived road tags, driving restrictions, hospital access, turn restrictions, traffic signals and actual emergency-vehicle privileges have not been comprehensively validated.
- Hospital access coordinates are approximate and have documented uncertainty; H02 and H03 are not confirmed exact emergency gates.
- Simulated speeds and closures are not live traffic data; no emergency-response or clinical effectiveness is established by this dataset.
- This candidate and the hospital locations remain pending formal team approval. Do not label them as the official frozen study inputs until that approval is recorded.

**Documentation revision:** 2026-12-18. Only documentation was expanded; the graph bytes, snapshot ID, checksums, metadata and hospital records remain unchanged.
