"""Shared A03 benchmark runner for frozen D03 OD/event scenarios.

The runner calls the current A02 public search interface. Search runtime includes
A02's per-query heuristic preparation; that preparation is also reported as a
separate diagnostic so it is not mistaken for model inference time.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import time
from typing import Iterable

from src.a02_baseline import CostModel, RoadGraph, search
from src.data_adapter import D03Dataset, D03Scenario


ALGORITHMS = ("dijkstra", "astar", "weighted_astar")
CSV_FIELDS = [
    "case_id",
    "scenario",
    "graph_sha",
    "event_hash",
    "event_signature",
    "algorithm",
    "objective",
    "weight",
    "repeat",
    "status",
    "runtime_ms",
    "heuristic_prepare_ms",
    "expansions",
    "unique_expansions",
    "reopen_count",
    "stale_pops",
    "heuristic_calls",
    "heuristic_fallbacks",
    "negative_clamps",
    "cost",
    "distance_km",
    "eta_s",
    "oracle_cost",
    "oracle_eta_s",
    "gap_pct",
    "path_json",
    "edge_ids_json",
    "error",
]


def _canonical_event_hash(scenario: D03Scenario) -> str:
    payload = {
        "case_id": scenario.case_id,
        "scenario": scenario.scenario,
        "slow_directed_edges": sorted(scenario.slow_directed_edges),
        "closed_directed_edges": sorted(scenario.closed_directed_edges),
    }
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _edge_lookup(
    graph: RoadGraph,
) -> dict[tuple[str, str, str], object]:
    """Index edges by direction as well as endpoints (parallel roads are valid)."""
    return {
        (edge.source, edge.target, edge.directed_edge_id): edge
        for outgoing in graph.adjacency.values()
        for edge in outgoing
    }


def _validate_result(
    result: dict,
    *,
    model: CostModel,
    start: str,
    goal: str,
    edges: dict[tuple[str, str, str], object],
) -> None:
    """Recompute route metrics and reject unknown, reversed, or closed edges."""
    status = result.get("status")
    path = result.get("path") or []
    edge_ids = result.get("directed_edge_ids") or []

    if status == "no_route":
        if path or edge_ids:
            raise ValueError("no_route result must not contain a path or directed edge IDs")
        return
    if status != "ok":
        raise ValueError(f"Unexpected A02 search status: {status!r}")
    if not path or path[0] != start or path[-1] != goal:
        raise ValueError("Returned path does not connect the requested start and goal")
    if len(edge_ids) != len(path) - 1:
        raise ValueError("Path length and directed edge ID count do not match")

    distance_km = 0.0
    eta_s = 0.0
    objective_cost = 0.0
    for index, edge_id in enumerate(edge_ids):
        source, target = path[index], path[index + 1]
        edge = edges.get((source, target, edge_id))
        if edge is None:
            raise ValueError(
                f"Route uses an unknown directed edge: {source}->{target} ({edge_id})"
            )

        edge_cost = model.edge_cost(edge)
        if edge_cost is None:
            raise ValueError(f"Route uses a closed directed edge: {edge_id}")

        distance_km += edge.distance_km
        eta_s += edge.distance_km / model.edge_speed(edge) * 3600.0
        objective_cost += edge_cost

    for field, recomputed in (
        ("distance_km", distance_km),
        ("eta_s", eta_s),
        ("cost", objective_cost),
    ):
        reported = result.get(field)
        if reported is None or not math.isclose(
            float(reported), recomputed, rel_tol=1e-8, abs_tol=1e-6
        ):
            raise ValueError(
                f"Reported {field} does not match route recomputation "
                f"(reported={reported}, recomputed={recomputed})"
            )


def _run_one(
    graph: RoadGraph,
    case: dict,
    scenario: D03Scenario,
    model: CostModel,
    algorithm: str,
    weight: float,
    graph_sha: str,
    repeat: int,
    edges: dict[tuple[str, str, str], object],
    event_signature: str | None,
) -> dict:
    start, goal = str(case["start"]), str(case["goal"])
    started = time.perf_counter()
    result: dict = {}
    try:
        # Current A02 search() does its own per-query heuristic preparation.
        # Do not pass the removed heuristic_scale keyword from the old runner.
        result = search(
            graph,
            start,
            goal,
            model,
            algorithm=algorithm,
            weight=weight,
        )
        runtime_ms = (time.perf_counter() - started) * 1000.0
        _validate_result(
            result,
            model=model,
            start=start,
            goal=goal,
            edges=edges,
        )
        status = result["status"]
        error = ""
    except Exception as exc:  # preserve failed runs as raw evidence
        runtime_ms = (time.perf_counter() - started) * 1000.0
        result = {}
        status = "error"
        error = f"{type(exc).__name__}: {exc}"

    return {
        "case_id": scenario.case_id,
        "scenario": scenario.scenario,
        "graph_sha": graph_sha,
        "event_hash": _canonical_event_hash(scenario),
        "event_signature": event_signature or "",
        "algorithm": algorithm,
        "objective": model.objective,
        "weight": weight if algorithm == "weighted_astar" else 1.0,
        "repeat": repeat,
        "status": status,
        "runtime_ms": runtime_ms,
        "heuristic_prepare_ms": result.get("heuristic_prepare_ms"),
        "expansions": result.get("expansions"),
        "unique_expansions": result.get("unique_expansions"),
        "reopen_count": result.get("reopen_count"),
        "stale_pops": result.get("stale_pops"),
        "heuristic_calls": result.get("heuristic_calls"),
        "heuristic_fallbacks": result.get("heuristic_fallbacks"),
        "negative_clamps": result.get("negative_clamps"),
        "cost": result.get("cost"),
        "distance_km": result.get("distance_km"),
        "eta_s": result.get("eta_s"),
        "oracle_cost": None,
        "oracle_eta_s": None,
        "gap_pct": None,
        "path_json": json.dumps(result.get("path", []), separators=(",", ":")),
        # Kept as edge_ids_json for CSV compatibility; values are A02
        # directed_edge_ids, not the legacy/ambiguous road IDs.
        "edge_ids_json": json.dumps(
            result.get("directed_edge_ids", []), separators=(",", ":")
        ),
        "error": error,
    }


def run_scenario(
    graph: RoadGraph,
    case: dict,
    scenario: D03Scenario,
    *,
    graph_sha: str,
    repeat: int = 1,
    objective: str = "time",
    weight: float = 1.5,
    event_signature: str | None = None,
    edge_lookup: dict[tuple[str, str, str], object] | None = None,
) -> list[dict]:
    """Run Dijkstra, A*, and Weighted A* on one identical OD/event input."""
    if repeat < 1:
        raise ValueError("repeat must be >= 1")
    if not math.isfinite(weight) or weight < 1:
        raise ValueError("weight must be finite and >= 1")

    model = scenario.cost_model(objective=objective)
    edges = edge_lookup if edge_lookup is not None else _edge_lookup(graph)
    rows = [
        _run_one(
            graph,
            case,
            scenario,
            model,
            algorithm,
            weight,
            graph_sha,
            repeat,
            edges,
            event_signature,
        )
        for algorithm in ALGORITHMS
    ]

    # Dijkstra is the oracle for the same objective and scenario.
    oracle = rows[0]
    oracle_status = oracle["status"]
    oracle_cost = oracle["cost"] if oracle_status == "ok" else None
    oracle_eta = oracle["eta_s"] if oracle_status == "ok" else None

    for row in rows:
        row["oracle_cost"] = oracle_cost
        row["oracle_eta_s"] = oracle_eta

        if row["status"] == "error" or oracle_status == "error":
            continue

        if oracle_status == "no_route":
            if row["status"] == "ok":
                row["status"] = "error"
                row["error"] = "Algorithm found a route while Dijkstra reported no_route"
            continue

        if row["status"] == "no_route":
            row["status"] = "error"
            row["error"] = "Algorithm reported no_route while Dijkstra found a valid route"
            continue

        if oracle_cost is not None:
            if oracle_cost > 0:
                row["gap_pct"] = (
                    100.0 * (float(row["cost"]) - oracle_cost) / oracle_cost
                )
            elif math.isclose(float(row["cost"]), 0.0, abs_tol=1e-12):
                row["gap_pct"] = 0.0

    return rows


def run_dataset(
    dataset: D03Dataset,
    *,
    repeats: int = 4,
    objective: str = "time",
    weight: float = 1.5,
    limit_scenarios: int | None = None,
) -> list[dict]:
    """Run frozen D03 scenarios (90 x 3 algorithms x 4 repeats = 1,080 rows)."""
    if repeats < 1:
        raise ValueError("repeats must be >= 1")
    if limit_scenarios is not None and limit_scenarios < 1:
        raise ValueError("limit_scenarios must be >= 1 when supplied")

    signature_lookup = {
        (str(item["case_id"]), str(item["scenario"])): item.get("event_signature")
        for item in dataset.event_manifest.get("events", [])
    }
    scenarios: Iterable[D03Scenario] = dataset.scenarios
    if limit_scenarios is not None:
        scenarios = dataset.scenarios[:limit_scenarios]

    shared_edge_lookup = _edge_lookup(dataset.graph)
    rows: list[dict] = []
    for scenario in scenarios:
        case = dataset.cases[scenario.case_id]
        signature = signature_lookup.get((scenario.case_id, scenario.scenario))
        for repeat in range(1, repeats + 1):
            rows.extend(
                run_scenario(
                    dataset.graph,
                    case,
                    scenario,
                    graph_sha=dataset.graph_sha256,
                    repeat=repeat,
                    objective=objective,
                    weight=weight,
                    event_signature=signature,
                    edge_lookup=shared_edge_lookup,
                )
            )
    return rows


def write_raw_csv(rows: list[dict], output_path: str | Path) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the shared A03 classical benchmark on frozen D03 inputs."
    )
    parser.add_argument("--graph", required=True, help="Path to frozen D02 graph JSON")
    parser.add_argument("--d03-dir", required=True, help="Directory containing D03 JSON inputs")
    parser.add_argument("--output", required=True, help="Destination raw CSV path")
    parser.add_argument(
        "--allow-candidate-snapshot",
        action="store_true",
        help="Explicitly allow an unapproved candidate graph for internal review only",
    )
    parser.add_argument("--repeats", type=int, default=4)
    parser.add_argument("--objective", choices=("time", "distance"), default="time")
    parser.add_argument("--weight", type=float, default=1.5)
    parser.add_argument(
        "--limit-scenarios",
        type=int,
        default=None,
        help="Optional smoke/pilot limit; omit to run all 90 scenarios",
    )
    args = parser.parse_args()

    dataset = D03Dataset.load(
        args.graph,
        args.d03_dir,
        allow_candidate_snapshot=args.allow_candidate_snapshot,
    )
    rows = run_dataset(
        dataset,
        repeats=args.repeats,
        objective=args.objective,
        weight=args.weight,
        limit_scenarios=args.limit_scenarios,
    )
    output = write_raw_csv(rows, args.output)

    counts: dict[str, int] = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1

    executed_scenarios = min(
        len(dataset.scenarios), args.limit_scenarios or len(dataset.scenarios)
    )
    print(f"Graph SHA-256: {dataset.graph_sha256}")
    print(f"Scenarios executed: {executed_scenarios}")
    print(f"Algorithms: {', '.join(ALGORITHMS)}")
    print(f"Repeats: {args.repeats}")
    print(f"Rows written: {len(rows)}")
    print(f"Status counts: {counts}")
    print(f"CSV: {output}")
    if dataset.snapshot_metadata.get("status") == "candidate":
        print(
            "WARNING: candidate snapshot only; outputs are internal review "
            "evidence, not official benchmark results."
        )


if __name__ == "__main__":
    main()
