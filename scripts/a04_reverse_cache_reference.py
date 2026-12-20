"""A04 reverse-Dijkstra cache cold/warm reference benchmark."""
from __future__ import annotations

import argparse
import csv
import datetime
import gc
import hashlib
import heapq
import json
import math
import statistics
import sys
import time
import tracemalloc
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.data_adapter import D03Dataset

GRAPH_SHA = "7a160ba119536bc9095976a6ed552ffb5618f334f2ea13b207da593267bda1b0"
A03_COMMIT = "ccd23734237a325377b392d6faaa83b24751c070"
ABS_TOL = 1e-6


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def event_key(slow_edges, closed_edges) -> str:
    payload = {
        "slow": sorted(str(value) for value in slow_edges),
        "closed": sorted(str(value) for value in closed_edges),
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def summarize(values) -> dict:
    ordered = sorted(float(value) for value in values)
    if not ordered:
        return {"count": 0, "mean": None, "median": None, "p95": None, "min": None, "max": None}
    p95_index = max(0, min(len(ordered) - 1, math.ceil(0.95 * len(ordered)) - 1))
    return {
        "count": len(ordered),
        "mean": statistics.fmean(ordered),
        "median": statistics.median(ordered),
        "p95": ordered[p95_index],
        "min": ordered[0],
        "max": ordered[-1],
    }


def build_reverse_index(graph):
    """Reverse adjacency retaining each directed edge identity."""
    reverse = {node_id: [] for node_id in graph.nodes}
    for outgoing in graph.adjacency.values():
        for edge in outgoing:
            reverse[edge.target].append((edge.source, edge))
    return reverse


def build_reverse_tree(reverse, goal, slow_edges, closed_edges):
    """Exact reverse-Dijkstra tree for the frozen time objective."""
    distances = {goal: 0.0}
    next_edges = {}
    queue = [(0.0, goal)]
    settled = set()

    while queue:
        cost, node = heapq.heappop(queue)
        if node in settled:
            continue
        if cost > distances.get(node, math.inf) + ABS_TOL:
            continue
        settled.add(node)

        for predecessor, edge in reverse.get(node, []):
            edge_id = edge.directed_edge_id
            if edge_id in closed_edges:
                continue
            speed_kmh = 12.0 if edge_id in slow_edges else 40.0
            candidate = cost + float(edge.distance_km) / speed_kmh * 3600.0
            if candidate + ABS_TOL < distances.get(predecessor, math.inf):
                distances[predecessor] = candidate
                next_edges[predecessor] = edge
                heapq.heappush(queue, (candidate, predecessor))

    return {"distances": distances, "next_edges": next_edges}


def reconstruct_route(tree, start, goal):
    """Warm query includes lookup and complete route reconstruction."""
    if start not in tree["distances"]:
        return None
    if start == goal:
        return {"path": [start], "directed_edge_ids": [], "eta_s": 0.0}

    path = [start]
    edge_ids = []
    node = start
    visited = set()

    while node != goal:
        if node in visited:
            raise ValueError("Cycle detected in reverse-cache next-edge pointers")
        visited.add(node)

        edge = tree["next_edges"].get(node)
        if edge is None or edge.source != node:
            raise ValueError("Missing or invalid reverse-cache next edge")

        edge_ids.append(edge.directed_edge_id)
        node = edge.target
        path.append(node)

        if len(path) > len(tree["distances"]) + 1:
            raise ValueError("Reverse-cache path exceeded its node bound")

    return {
        "path": path,
        "directed_edge_ids": edge_ids,
        "eta_s": tree["distances"][start],
    }


def run_reference(graph_path: Path, d03_dir: Path, d05_dir: Path, output_dir: Path) -> dict:
    main_dir = d05_dir / "main_go"
    manifest_path = d05_dir / "D05_delivery_manifest.json"
    raw_path = main_dir / "raw_results.csv"
    schedule_path = main_dir / "execution_schedule.json"

    for path in (manifest_path, raw_path, schedule_path):
        if not path.is_file():
            raise FileNotFoundError(path)

    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    if manifest.get("a03_release_commit") != A03_COMMIT:
        raise ValueError("Unexpected A03 release commit in D05 manifest")
    if manifest.get("graph_sha256") != GRAPH_SHA:
        raise ValueError("D05 graph hash differs from frozen graph")

    actual_graph_hash = sha256_file(graph_path)
    if actual_graph_hash != GRAPH_SHA:
        raise ValueError("Frozen graph checksum mismatch")

    dataset = D03Dataset.load(
        graph_path,
        d03_dir,
        allow_candidate_snapshot=True,
        verify_checksums=True,
        strict_counts=True,
    )
    graph = dataset.graph
    scenarios = {(scenario.case_id, scenario.scenario): scenario for scenario in dataset.scenarios}

    with raw_path.open("r", encoding="utf-8-sig", newline="") as stream:
        raw_rows = list(csv.DictReader(stream))
    schedule = json.loads(schedule_path.read_text(encoding="utf-8-sig"))

    dijkstra_rows = {
        int(row["run_id"]): row
        for row in raw_rows
        if row.get("algorithm") == "Dijkstra"
    }
    dijkstra_jobs = [
        job for job in schedule
        if job.get("algorithm") == "dijkstra"
    ]
    if len(dijkstra_rows) != 270 or len(dijkstra_jobs) != 270:
        raise ValueError("Expected 270 Dijkstra jobs and 270 raw result rows")

    # Only identical destination + directed-event state can share a tree.
    groups = defaultdict(list)
    for job in dijkstra_jobs:
        pair = (str(job["case_id"]), str(job["scenario"]))
        scenario = scenarios.get(pair)
        if scenario is None:
            raise ValueError("D05 schedule references an unknown D03 scenario")

        case = dataset.cases[pair[0]]
        slow = tuple(sorted(scenario.slow_directed_edges))
        closed = tuple(sorted(scenario.closed_directed_edges))
        key = (str(case["goal"]), event_key(slow, closed))
        groups[key].append({
            "run_id": int(job["run_id"]),
            "case_id": pair[0],
            "scenario": pair[1],
            "start": str(case["start"]),
            "goal": str(case["goal"]),
            "slow": slow,
            "closed": closed,
        })

    # Graph/D03 are already loaded. tracemalloc below isolates Python allocations
    # created by the static reverse index and one event-specific reverse tree.
    tracemalloc.start()
    index_started = time.perf_counter_ns()
    reverse = build_reverse_index(graph)
    index_build_ms = (time.perf_counter_ns() - index_started) / 1_000_000.0
    index_retained_bytes, _ = tracemalloc.get_traced_memory()

    tree_build_times = []
    warm_query_times = []
    cold_amortized_times = []
    dijkstra_search_times = []
    max_tree_extra_bytes = 0
    max_tree_nodes = 0
    max_tree_next_edges = 0
    no_route_count = 0
    validated_count = 0
    cache_groups = []

    for cache_key, jobs in groups.items():
        first = jobs[0]
        slow_edges = set(first["slow"])
        closed_edges = set(first["closed"])
        goal = first["goal"]

        build_started = time.perf_counter_ns()
        tree = build_reverse_tree(reverse, goal, slow_edges, closed_edges)
        build_ms = (time.perf_counter_ns() - build_started) / 1_000_000.0
        tree_build_times.append(build_ms)

        _, peak_bytes = tracemalloc.get_traced_memory()
        max_tree_extra_bytes = max(
            max_tree_extra_bytes,
            max(0, peak_bytes - index_retained_bytes),
        )
        max_tree_nodes = max(max_tree_nodes, len(tree["distances"]))
        max_tree_next_edges = max(max_tree_next_edges, len(tree["next_edges"]))

        for job in sorted(jobs, key=lambda item: item["run_id"]):
            query_started = time.perf_counter_ns()
            route = reconstruct_route(tree, job["start"], job["goal"])
            warm_ms = (time.perf_counter_ns() - query_started) / 1_000_000.0
            warm_query_times.append(warm_ms)

            raw = dijkstra_rows[job["run_id"]]
            raw_status = raw.get("status")

            if raw_status == "no_route":
                if route is not None:
                    raise ValueError("Reverse cache found a route but Dijkstra says no_route")
                no_route_count += 1
            elif raw_status == "ok":
                if route is None:
                    raise ValueError("Reverse cache found no route but Dijkstra says ok")
                if not math.isclose(
                    route["eta_s"], float(raw["eta_s"]),
                    rel_tol=1e-8, abs_tol=ABS_TOL,
                ):
                    raise ValueError("Reverse-cache ETA differs from Dijkstra ETA")

                recomputed_distance = 0.0
                for index, edge_id in enumerate(route["directed_edge_ids"]):
                    source = route["path"][index]
                    target = route["path"][index + 1]
                    matches = [
                        edge for edge in graph.adjacency.get(source, [])
                        if edge.target == target and edge.directed_edge_id == edge_id
                    ]
                    if len(matches) != 1 or edge_id in closed_edges:
                        raise ValueError("Reverse-cache route uses an invalid or closed directed edge")
                    recomputed_distance += float(matches[0].distance_km)

                if not math.isclose(
                    recomputed_distance, float(raw["distance_km"]),
                    rel_tol=1e-8, abs_tol=ABS_TOL,
                ):
                    raise ValueError("Reverse-cache distance differs from Dijkstra route")
            else:
                raise ValueError("Unexpected Dijkstra status: " + str(raw_status))

            validated_count += 1
            dijkstra_search_times.append(float(raw["search_wall_ms"]))
            cold_amortized_times.append(
                index_build_ms / len(dijkstra_jobs) + build_ms / len(jobs) + warm_ms
            )

        cache_groups.append({
            "goal": goal,
            "event_key_sha256": cache_key[1],
            "queries_reused": len(jobs),
        })
        del tree
        gc.collect()

    _, total_peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    if validated_count != 270:
        raise ValueError("Not all Dijkstra queries were validated by reverse cache")

    cold_total_ms = index_build_ms + sum(tree_build_times) + sum(warm_query_times)
    warm_stats = summarize(warm_query_times)
    cold_stats = summarize(cold_amortized_times)
    dijkstra_stats = summarize(dijkstra_search_times)

    warm_faster = sum(
        warm < baseline
        for warm, baseline in zip(warm_query_times, dijkstra_search_times)
    )
    cold_faster = sum(
        cold < baseline
        for cold, baseline in zip(cold_amortized_times, dijkstra_search_times)
    )

    report = {
        "report_id": "ambulance-a04-reverse-cache-reference-v1",
        "task": "A04",
        "status": "PASS",
        "generated_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "provenance": {
            "a03_release_commit": manifest.get("a03_release_commit"),
            "graph_sha256": actual_graph_hash,
            "d05_raw_results_sha256": sha256_file(raw_path),
            "d05_schedule_sha256": sha256_file(schedule_path),
        },
        "workload": {
            "dijkstra_queries": len(dijkstra_jobs),
            "distinct_od_scenario_pairs": len(scenarios),
            "distinct_goal_event_cache_keys": len(groups),
            "cache_reuse_queries": len(dijkstra_jobs) - len(groups),
            "mean_queries_per_cache_key": statistics.fmean(len(items) for items in groups.values()),
            "queries_validated": validated_count,
            "no_route_queries": no_route_count,
        },
        "timing_ms": {
            "static_reverse_index_build": index_build_ms,
            "event_tree_build_total": sum(tree_build_times),
            "event_tree_build_per_key": summarize(tree_build_times),
            "warm_lookup_and_route_reconstruction": warm_stats,
            "cold_amortized_per_query": cold_stats,
            "cold_total_workload": cold_total_ms,
            "cold_total_average_per_query": cold_total_ms / validated_count,
            "dijkstra_search_reference": dijkstra_stats,
            "warm_queries_faster_than_dijkstra_count": warm_faster,
            "cold_amortized_queries_faster_than_dijkstra_count": cold_faster,
        },
        "memory": {
            "static_reverse_index_retained_python_bytes": index_retained_bytes,
            "largest_event_tree_incremental_peak_python_bytes": max_tree_extra_bytes,
            "tracemalloc_peak_bytes": total_peak_bytes,
            "largest_cached_tree_nodes": max_tree_nodes,
            "largest_cached_tree_next_edges": max_tree_next_edges,
            "measurement_note": (
                "Python allocations of reverse index/event tree only; preloaded graph/D03 "
                "objects and native allocations are excluded."
            ),
        },
        "cache_groups": cache_groups,
        "limitations": [
            "Reference experiment only; not part of D05's timed algorithm matrix.",
            "Warm time includes lookup plus full route reconstruction, not lookup-only.",
            "Cold time includes one static reverse-index build, event-tree builds and all warm queries.",
            "A tree is reusable only for the exact destination and identical directed slow/closed event sets.",
            "Only three repeats per frozen OD/scenario are available; do not extrapolate reuse depth to a production workload.",
            "Memory is tracemalloc Python allocation, not full process RSS.",
        ],
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "a04_reverse_cache_reference.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )

    lines = [
        "# A04 — Reverse-Dijkstra Cache Reference",
        "",
        "- Status: **PASS**",
        "- Dijkstra queries validated: {}/270".format(validated_count),
        "- Reachable / no-route: {} / {}".format(validated_count - no_route_count, no_route_count),
        "- Distinct (goal, event) keys: {}".format(len(groups)),
        "- Reuses across repeated queries: {}".format(len(dijkstra_jobs) - len(groups)),
        "",
        "## Timing (ms)",
        "",
        "| Measurement | Median | P95 | Mean |",
        "|---|---:|---:|---:|",
        "| Warm lookup + reconstruction | {median} | {p95} | {mean} |".format(**warm_stats),
        "| Cold amortized per query | {median} | {p95} | {mean} |".format(**cold_stats),
        "| Dijkstra search reference | {median} | {p95} | {mean} |".format(**dijkstra_stats),
        "",
        "- Static reverse-index build: {:.6f} ms".format(index_build_ms),
        "- All event-tree builds: {:.6f} ms".format(sum(tree_build_times)),
        "- Cold total workload: {:.6f} ms".format(cold_total_ms),
        "",
        "## Memory",
        "",
        "- Static reverse index retained: {:.3f} MiB".format(index_retained_bytes / 1048576),
        "- Largest event-tree incremental peak: {:.3f} MiB".format(max_tree_extra_bytes / 1048576),
        "- Largest tree: {} nodes / {} next edges".format(max_tree_nodes, max_tree_next_edges),
        "",
        "## Limits",
        "",
        "- Warm includes full route reconstruction; it is not lookup-only.",
        "- Cold includes the static index, event-tree builds and warm queries.",
        "- Event changes require another tree.",
        "- Three repeats per OD/scenario limit reuse; do not generalize to deployment.",
        "- Memory excludes graph/D03 loading and native allocations.",
        "- This reference is separate from D05's timed benchmark matrix.",
        "",
    ]
    (output_dir / "A04_REVERSE_CACHE_REFERENCE.md").write_text(
        "\n".join(lines),
        encoding="utf-8",
    )
    return report


def main():
    parser = argparse.ArgumentParser(description="A04 reverse-Dijkstra cold/warm cache reference")
    parser.add_argument("--graph", required=True, type=Path)
    parser.add_argument("--d03-dir", required=True, type=Path)
    parser.add_argument("--d05-dir", required=True, type=Path)
    parser.add_argument("--output-dir", type=Path, default=Path("results/a04"))
    args = parser.parse_args()

    try:
        report = run_reference(args.graph, args.d03_dir, args.d05_dir, args.output_dir)
    except Exception as exc:
        print("Reverse-cache reference failed: {}: {}".format(type(exc).__name__, exc))
        return 2

    print(json.dumps({
        "status": report["status"],
        "workload": report["workload"],
        "timing_ms": report["timing_ms"],
        "memory": report["memory"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
