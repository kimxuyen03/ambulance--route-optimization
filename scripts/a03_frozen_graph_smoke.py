"""Execute A03's classical runner against the real frozen candidate graph.

This is a graph-level smoke test only. It deliberately does not fabricate or
replace the missing frozen D03 OD/event dataset.
"""
from __future__ import annotations

from collections import deque
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.data_adapter import D03Scenario
from src.a02_baseline import RoadGraph
from src.runner import ALGORITHMS, run_scenario, write_raw_csv


SNAPSHOT = ROOT / "data" / "hanoi-road-snapshot-candidate-v1"
GRAPH_PATH = SNAPSHOT / "hanoi-road-graph.json"
METADATA_PATH = SNAPSHOT / "metadata.json"
HOSPITAL_PATH = SNAPSHOT / "hospital_manifest.json"
OUTPUT_PATH = ROOT / "results" / "a03_frozen_graph_smoke.csv"
SUMMARY_PATH = ROOT / "results" / "a03_frozen_graph_smoke_summary.txt"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def choose_reachable_goal(graph: RoadGraph, start: str, target_depth: int = 8) -> str:
    """Choose a deterministic directed-reachable smoke destination."""
    queue = deque([(start, 0)])
    visited = {start}

    while queue:
        node, depth = queue.popleft()
        if depth >= target_depth and node != start:
            return node
        for edge in graph.adjacency[node]:
            if edge.target not in visited:
                visited.add(edge.target)
                queue.append((edge.target, depth + 1))

    raise RuntimeError(f"No directed-reachable destination found from {start}")


def main() -> None:
    for path in (GRAPH_PATH, METADATA_PATH, HOSPITAL_PATH):
        if not path.is_file():
            raise FileNotFoundError(f"Required frozen snapshot file missing: {path}")

    graph_hash = sha256(GRAPH_PATH)
    metadata = json.loads(METADATA_PATH.read_text(encoding="utf-8"))
    hospital_manifest = json.loads(HOSPITAL_PATH.read_text(encoding="utf-8"))

    if graph_hash != str(metadata.get("sha256", "")).lower():
        raise ValueError("Frozen graph SHA-256 does not match metadata.json")
    if graph_hash != str(hospital_manifest.get("graph_sha256", "")).lower():
        raise ValueError("Frozen graph SHA-256 does not match hospital_manifest.json")

    snapshot_status = str(metadata.get("status", "")).lower()
    if snapshot_status != "candidate":
        raise ValueError(
            f"Expected the documented candidate snapshot, got {snapshot_status!r}"
        )

    graph = RoadGraph.from_json(GRAPH_PATH)
    hospitals = hospital_manifest.get("hospitals", [])
    if not hospitals:
        raise ValueError("hospital_manifest.json contains no hospitals")

    start = str(hospitals[0]["snapped_node_id"])
    if start not in graph.nodes:
        raise ValueError(f"Hospital start node is not in graph: {start}")
    goal = choose_reachable_goal(graph, start)

    case_id = "A03-FROZEN-GRAPH-SMOKE"
    case = {"id": case_id, "start": start, "goal": goal}
    scenario = D03Scenario(case_id, "normal", (), ())

    rows = run_scenario(
        graph,
        case,
        scenario,
        graph_sha=graph_hash,
        repeat=1,
        objective="time",
        weight=1.5,
    )

    if [row["algorithm"] for row in rows] != list(ALGORITHMS):
        raise AssertionError("Runner did not return the expected algorithms")
    errors = [row for row in rows if row["status"] != "ok"]
    if errors:
        raise AssertionError(
            "A03 runner smoke failed: "
            + "; ".join(
                f'{row["algorithm"]}: {row["status"]} {row["error"]}'
                for row in errors
            )
        )

    write_raw_csv(rows, OUTPUT_PATH)

    summary_lines = [
        "A03 FROZEN GRAPH SMOKE: PASS",
        "Scope: real frozen D02 candidate graph; one deterministic graph-level OD smoke case.",
        "This is NOT the full frozen D03 90-scenario benchmark.",
        f"Snapshot status: {snapshot_status}",
        f"Graph SHA-256: {graph_hash}",
        f"Nodes: {len(graph.nodes)}",
        f"Directed edges: {graph.directed_edge_count}",
        f"Start node: {start}",
        f"Goal node: {goal}",
        f"Algorithms: {', '.join(ALGORITHMS)}",
        f"Rows: {len(rows)}",
        "Statuses: " + ", ".join(f'{row["algorithm"]}={row["status"]}' for row in rows),
    ]
    for row in rows:
        summary_lines.append(
            f'{row["algorithm"]}: runtime_ms={row["runtime_ms"]:.3f}, '
            f'expansions={row["expansions"]}, cost={row["cost"]}, '
            f'distance_km={row["distance_km"]}, eta_s={row["eta_s"]}, '
            f'gap_pct={row["gap_pct"]}'
        )

    SUMMARY_PATH.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY_PATH.write_text("\n".join(summary_lines) + "\n", encoding="utf-8")
    print("\n".join(summary_lines))
    print(f"Raw CSV: {OUTPUT_PATH.relative_to(ROOT)}")
    print(f"Summary: {SUMMARY_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
